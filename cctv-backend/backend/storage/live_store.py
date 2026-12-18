"""Durable live camera sessions, one-second metrics, and review alerts."""

from collections import Counter
from contextlib import contextmanager
import json
import sqlite3

from backend import config_manager


@contextmanager
def connect():
    db = sqlite3.connect(config_manager.DATA_DIR / "live_camera.sqlite3", timeout=5)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connect() as db:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS live_sessions (
                id TEXT PRIMARY KEY, source TEXT NOT NULL, started_at TEXT NOT NULL,
                ended_at TEXT, state TEXT NOT NULL, detector TEXT NOT NULL, device TEXT
            );
            CREATE TABLE IF NOT EXISTS live_samples (
                session_id TEXT NOT NULL, second INTEGER NOT NULL,
                observed INTEGER NOT NULL, people_sum INTEGER NOT NULL,
                people_peak INTEGER NOT NULL, objects_peak INTEGER NOT NULL,
                motion_peak REAL NOT NULL, classes TEXT NOT NULL, entries INTEGER, exits INTEGER,
                PRIMARY KEY (session_id, second)
            );
            CREATE TABLE IF NOT EXISTS live_alerts (
                id TEXT PRIMARY KEY, session_id TEXT NOT NULL, seconds REAL NOT NULL,
                timestamp TEXT NOT NULL, category TEXT NOT NULL, message TEXT NOT NULL,
                level TEXT NOT NULL, acknowledged_at TEXT
            );
            CREATE INDEX IF NOT EXISTS live_alert_session ON live_alerts (session_id, seconds);
            CREATE INDEX IF NOT EXISTS live_alert_time ON live_alerts (timestamp DESC);
        """)
        db.execute("""
            UPDATE live_sessions SET state='interrupted', ended_at=? WHERE ended_at IS NULL
        """, (config_manager.utc_now_iso(),))


def begin(session_id, source, detector):
    with connect() as db:
        db.execute("""
            INSERT INTO live_sessions (id, source, started_at, state, detector)
            VALUES (?, ?, ?, 'active', ?)
        """, (session_id, source, config_manager.utc_now_iso(), detector))


def finish(session_id, state):
    with connect() as db:
        db.execute("""
            UPDATE live_sessions SET state=?, ended_at=? WHERE id=? AND ended_at IS NULL
        """, (state, config_manager.utc_now_iso(), session_id))


class Second:
    """Keep the peak within a second, including between dashboard refreshes."""

    def __init__(self, second):
        self.second = second
        self.observed = self.people_sum = self.people_peak = self.objects_peak = 0
        self.motion_peak = 0.0
        self.classes = Counter()
        self.entries = self.exits = None

    def add(self, counts, classes, motion):
        self.observed += 1
        self.people_sum += counts["people"]
        self.people_peak = max(self.people_peak, counts["people"])
        self.objects_peak = max(self.objects_peak, counts["objects"])
        self.motion_peak = max(self.motion_peak, motion)
        self.classes |= classes
        if counts["estimate"] is not None:
            self.entries, self.exits = counts["entries"], counts["exits"]


def save_second(session_id, sample, device):
    with connect() as db:
        db.execute("""
            INSERT INTO live_samples VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (session_id, sample.second, sample.observed, sample.people_sum, sample.people_peak,
              sample.objects_peak, sample.motion_peak, json.dumps(dict(sample.classes)),
              sample.entries, sample.exits))
        db.execute("""
            UPDATE live_sessions SET device=? WHERE id=? AND device IS NOT ?
        """, (device, session_id, device))


def add_alert(session_id, event_id, seconds, category, message, level="warning"):
    with connect() as db:
        db.execute("""
            INSERT OR IGNORE INTO live_alerts
            (id, session_id, seconds, timestamp, category, message, level)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (event_id, session_id, round(seconds, 2), config_manager.utc_now_iso(),
              category, message, level))


def alerts(unread_only=False, limit=100):
    if type(unread_only) is not bool or type(limit) is not int or not 0 <= limit <= 100:
        raise ValueError("Invalid alert filter")
    with connect() as db:
        entries = db.execute("""
            SELECT * FROM live_alerts
            WHERE NOT ? OR acknowledged_at IS NULL ORDER BY timestamp DESC, rowid DESC LIMIT ?
        """, (unread_only, limit)).fetchall()
        unread = db.execute("SELECT COUNT(*) FROM live_alerts WHERE acknowledged_at IS NULL").fetchone()[0]
    return {"items": [dict(row) for row in entries], "unread": unread}


def acknowledge(alert_id):
    if not isinstance(alert_id, str):
        raise ValueError("Choose an alert")
    with connect() as db:
        return db.execute("""
            UPDATE live_alerts SET acknowledged_at=? WHERE id=? AND acknowledged_at IS NULL
        """, (config_manager.utc_now_iso(), alert_id)).rowcount == 1


def history():
    with connect() as db:
        rows = db.execute("SELECT * FROM live_sessions ORDER BY rowid DESC LIMIT 100").fetchall()
    return [dict(row) for row in rows]


def report(session_id):
    if not isinstance(session_id, str):
        raise ValueError("Choose a camera session")
    with connect() as db:
        db.execute("BEGIN")
        session = db.execute("SELECT * FROM live_sessions WHERE id=?", (session_id,)).fetchone()
        if session is None:
            return None
        totals = dict(db.execute("""
            SELECT COALESCE(SUM(observed), 0) AS samples, MAX(second) AS last_second,
                   MAX(people_peak) AS peak_people,
                   ROUND(1.0 * SUM(people_sum) / SUM(observed), 2) AS mean_people,
                   MAX(objects_peak) AS peak_objects, MAX(motion_peak) AS peak_motion,
                   MAX(entries) AS entries, MAX(exits) AS exits
            FROM live_samples WHERE session_id=?
        """, (session_id,)).fetchone())
        step = max(1, (max(0, totals["last_second"] or 0) + 240) // 240)
        timeline = db.execute("""
            SELECT second / ? * ? AS seconds, MAX(people_peak) AS people,
                   MAX(objects_peak) AS objects, MAX(motion_peak) AS motion
            FROM live_samples WHERE session_id=? GROUP BY 1 ORDER BY 1
        """, (step, step, session_id)).fetchall()
        alert_counts = dict(db.execute("""
            SELECT category, COUNT(*) FROM live_alerts WHERE session_id=? GROUP BY category
        """, (session_id,)).fetchall())
        recent_alerts = db.execute("""
            SELECT * FROM live_alerts WHERE session_id=? ORDER BY rowid DESC LIMIT 100
        """, (session_id,)).fetchall()
        classes = Counter()
        for classes_json, in db.execute(
            "SELECT DISTINCT classes FROM live_samples WHERE session_id=?", (session_id,)
        ):
            classes |= Counter(json.loads(classes_json))

    summary = []
    if totals["samples"]:
        summary.append(
            f"YOLO analyzed {totals['samples']:,} frames. Visible people peaked at "
            f"{totals['peak_people']} and averaged {totals['mean_people']:g} per analyzed frame."
        )
        summary.append(f"Peak measured scene motion was {totals['peak_motion']:g}% of the analyzed area.")
        if classes:
            top = ", ".join(f"{label} ({count})" for label, count in classes.most_common(5))
            summary.append(f"Object class peaks per frame included {top}.")
    else:
        summary.append("No analyzed camera frames have been saved for this session.")
    if alert_counts:
        summary.append(f"{sum(alert_counts.values())} events were logged for operator review.")
    return {"session": dict(session), "totals": totals, "summary": summary,
            "objects": dict(classes), "alert_counts": alert_counts, "timeline_step_seconds": step,
            "timeline": [dict(row) for row in timeline], "alerts": [dict(row) for row in recent_alerts]}
