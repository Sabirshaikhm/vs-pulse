"""Store Telegram recipients and their last delivered live alert."""

from datetime import datetime, timedelta, timezone
import re

from backend.storage import live_store

LIMIT = 6
ALERT_MAX_AGE = 20


def valid_chat_id(value):
    return isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,15}", value) is not None


def ensure_table(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS telegram_recipients (
            chat_id TEXT PRIMARY KEY,
            last_alert INTEGER NOT NULL
        )
    """)


def list_recipients():
    with live_store.connect() as db:
        ensure_table(db)
        return [row["chat_id"] for row in db.execute(
            "SELECT chat_id FROM telegram_recipients ORDER BY rowid"
        )]


def save_recipients(chat_ids):
    if not isinstance(chat_ids, list) or any(not valid_chat_id(item) for item in chat_ids):
        return {"ok": False, "message": "Enter positive numeric Telegram chat IDs."}

    unique_ids = list(dict.fromkeys(chat_ids))
    if len(unique_ids) > LIMIT:
        return {"ok": False, "message": "Add up to six Telegram chats."}

    with live_store.connect() as db:
        ensure_table(db)
        db.execute("BEGIN IMMEDIATE")
        existing = {row["chat_id"] for row in db.execute("SELECT chat_id FROM telegram_recipients")}
        latest = db.execute("SELECT COALESCE(MAX(rowid), 0) FROM live_alerts").fetchone()[0]

        db.executemany(
            "DELETE FROM telegram_recipients WHERE chat_id = ?",
            [(chat_id,) for chat_id in existing - set(unique_ids)],
        )
        db.executemany(
            "INSERT INTO telegram_recipients (chat_id, last_alert) VALUES (?, ?)",
            [(chat_id, latest) for chat_id in unique_ids if chat_id not in existing],
        )

    return {"ok": True, "chat_ids": unique_ids}


def pending_alerts(category):
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=ALERT_MAX_AGE)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    with live_store.connect() as db:
        ensure_table(db)
        return db.execute("""
            SELECT recipients.chat_id, alerts.rowid AS sequence,
                   alerts.timestamp, alerts.category, alerts.message
            FROM telegram_recipients AS recipients
            JOIN live_alerts AS alerts ON alerts.rowid > recipients.last_alert
            WHERE alerts.category = ? AND alerts.timestamp >= ?
            ORDER BY recipients.chat_id, alerts.rowid
        """, (category, cutoff)).fetchall()


def still_pending(chat_id, sequence):
    with live_store.connect() as db:
        return db.execute("""
            SELECT 1 FROM telegram_recipients WHERE chat_id = ? AND last_alert < ?
        """, (chat_id, sequence)).fetchone() is not None


def mark_delivered(chat_id, sequence):
    with live_store.connect() as db:
        db.execute("""
            UPDATE telegram_recipients SET last_alert = MAX(last_alert, ?) WHERE chat_id = ?
        """, (sequence, chat_id))