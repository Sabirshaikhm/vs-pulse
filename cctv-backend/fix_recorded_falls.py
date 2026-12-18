"""Enable review of short, visible drops in uploaded VisionPulse clips."""

from pathlib import Path

path = Path(__file__).resolve().parent / "cctv-backend" / "backend" / "vision.py"
source = path.read_text(encoding="utf-8")
marker = "class RecordedDropReview:"

if marker in source:
    print("The short recorded-fall rule is already installed.")
    raise SystemExit(0)


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise SystemExit(
            "This vision.py differs from the expected version. No changes were saved."
        )
    source = source.replace(old, new, 1)


if 'self.events = Events({**c, "flag_falls": False} if self.live else c)' in source:
    replace(
        '        self.events = Events({**c, "flag_falls": False} if self.live else c)\n'
        '        if self.live:\n'
        '            self.interaction_review = LiveInteractionReview()\n'
        '            self.fall_review = LiveFallReview(c["fall_seconds"])',
        '        self.events = Events({**c, "flag_falls": False})\n'
        '        self.fall_review = LiveFallReview(c["fall_seconds"])\n'
        '        if self.live:\n'
        '            self.interaction_review = LiveInteractionReview()',
    )
    replace(
        '        if self.live:\n'
        '            if c["flag_falls"]:\n'
        '                new_events.extend(self.fall_review.update(people, timestamp))',
        '        if c["flag_falls"]:\n'
        '            falls = self.fall_review.update(people, timestamp)\n'
        '            new_events.extend(falls)\n'
        '            if not self.live:\n'
        '                self.events.events.extend(falls)\n\n'
        '        if self.live:',
    )

for old_comment in (
    "# Live sessions use the pose sequence above. Recorded clips use Events.",
    "# Live fall detection uses the pose sequence below. Recorded clips use Events.",
):
    source = source.replace(old_comment, "# Use pose-based fall review in both analysis modes.")

replace(
    '        self.fall_review = LiveFallReview(c["fall_seconds"])\n',
    '        self.fall_review = LiveFallReview(c["fall_seconds"])\n'
    '        if not self.live:\n'
    '            self.recorded_drop_review = RecordedDropReview()\n',
)

replace(
    '''            if not self.live:
                self.events.events.extend(falls)''',
    '''            if not self.live:
                self.events.events.extend(falls)
                drop = self.recorded_drop_review.update(people, timestamp)
                if drop is not None and not falls:
                    row, start = drop
                    track = self.fall_review.tracks.setdefault(
                        row["id"], FallTrack(timestamp)
                    )
                    if track.label != "Possible fall":
                        track.label = "Possible fall"
                        row["fall_overlay"] = track.label
                        event = {
                            "event_id": uuid4().hex,
                            "category": "Possible fall",
                            "seconds": round(start, 3),
                            "description": (
                                "The person dropped quickly and went sideways. "
                                "Review this moment in the recording."
                            ),
                            "review": "Needs review",
                        }
                        new_events.append(event)
                        self.events.events.append(event)''',
)

rule = '''class RecordedDropReview:
    """Review brief, clearly visible drops in single-person sequences."""

    def __init__(self):
        self.previous = None
        self.upright = None
        self.down_since = None

    def clear(self):
        self.previous = None
        self.upright = None
        self.down_since = None

    def update(self, people, timestamp):
        visible = [row for row in people if row["confidence"] >= 0.20]
        if len(visible) != 1 or visible[0]["id"] is None:
            if len(visible) > 1 or (
                self.previous is not None and timestamp - self.previous[0] > 0.35
            ):
                self.clear()
            return None

        row = visible[0]
        x1, y1, x2, y2 = row["box"]
        height = max(1, y2 - y1)
        ratio = (x2 - x1) / height
        center = ((x1 + x2) / 2, (y1 + y2) / 2)

        previous = self.previous
        if previous is not None:
            previous_time, previous_center, previous_height, previous_ratio = previous
            nearby = hypot(
                center[0] - previous_center[0], center[1] - previous_center[1]
            ) <= 0.65 * previous_height
            if not nearby or timestamp - previous_time > 0.35:
                self.clear()
                previous = None

        self.previous = (timestamp, center, height, ratio)
        if ratio <= 0.65 and height >= 45:
            if previous is not None and previous[3] <= 0.65:
                self.upright = (timestamp, y1, center[1], height)
            self.down_since = None
            return None

        if self.upright is None:
            return None

        upright_time, upright_top, upright_center_y, upright_height = self.upright
        if timestamp - upright_time > 0.9:
            self.upright = None
            self.down_since = None
            return None

        down = (
            ratio >= 1.12
            and height <= 0.82 * upright_height
            and y1 - upright_top >= 0.21 * upright_height
            and center[1] - upright_center_y >= 0.08 * upright_height
        )
        if not down:
            self.down_since = None
            return None

        if self.down_since is None:
            self.down_since = timestamp
            return None

        if timestamp <= self.down_since:
            return None

        start = self.down_since
        self.upright = None
        self.down_since = None
        return row, start


'''

replace("class LiveInteractionReview:", rule + "class LiveInteractionReview:")
compile(source, str(path), "exec")

temporary = path.with_suffix(".vp.tmp")
temporary.write_text(source, encoding="utf-8")
temporary.replace(path)

print("Installed the short recorded-fall rule. Restart the backend and reprocess the original clip.")