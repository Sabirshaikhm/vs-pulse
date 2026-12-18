"""One isolated inference pipeline per video analysis session."""

import csv
import json
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import atan2, degrees, hypot
from uuid import uuid4

import cv2
import numpy as np

from backend.setup_models import MODELS as MODELS
from backend.ai import pose
from backend.ai.activity import Activities
from backend.ai.events import Events
from backend.ai.models import Models
from backend.ai.movement import Movement
from backend.ai.occupancy import Occupancy
from backend.ai.options import validate
from backend.ai.tracking import Tracks
from backend.processing.live_motion import LiveMotion


FIELDS = [
    "frame", "seconds", "class_id", "label", "confidence", "id",
    "box", "x", "y", "displacement", "activity", "heuristic_score",
    "torso", "left_knee", "right_knee", "left_hip", "right_hip", "points",
]


def blur_heads(image, rows):
    """Apply best-effort masking to the upper part of detected people."""
    h, w = image.shape[:2]

    for row in rows:
        if row["label"] != "person":
            continue

        x, y, x2, y2 = row["box"]
        bottom = y + max(1, (y2 - y) // 3)
        points = [point for point in row.get("points", [])[:5] if point]

        if points:
            pad = max(12, (x2 - x) // 3)
            x = min(x, min(point[0] for point in points) - pad)
            y = min(y, min(point[1] for point in points) - pad)
            x2 = max(x2, max(point[0] for point in points) + pad)
            bottom = max(bottom, max(point[1] for point in points) + pad)

        patch = image[max(y, 0):min(h, bottom), max(0, x):min(w, x2)]
        if patch.size:
            patch[:] = cv2.GaussianBlur(
                patch, (0, 0), max(8, min(patch.shape[:2]) / 5)
            )


@dataclass
class FallTrack:
    last_pose: float
    upright_at: float | None = None
    down_since: float | None = None
    down_samples: int = 0
    label: str = ""


class LiveFallReview:
    """Check torso tilt and box shape across fresh pose samples."""

    def __init__(self, minimum_seconds):
        self.minimum_seconds = minimum_seconds
        self.tracks = {}

    def update(self, people, timestamp):
        self.tracks = {
            key: track for key, track in self.tracks.items()
            if timestamp - track.last_pose <= 3.0
        }
        events = []

        for row in people:
            track_id = row["id"]
            if track_id is None:
                continue

            points = row.get("points")
            track = self.tracks.get(track_id)

            if not points or any(points[i] is None for i in (5, 6, 11, 12)):
                if track and track.label:
                    row["fall_overlay"] = track.label
                continue

            sx = (points[5][0] + points[6][0]) / 2
            sy = (points[5][1] + points[6][1]) / 2
            hx = (points[11][0] + points[12][0]) / 2
            hy = (points[11][1] + points[12][1]) / 2
            dx, dy = abs(hx - sx), abs(hy - sy)

            if hypot(dx, dy) < 5:
                continue

            tilt = degrees(atan2(dx, dy))
            x1, y1, x2, y2 = row["box"]
            shape = (x2 - x1) / max(1, y2 - y1)

            track = self.tracks.setdefault(track_id, FallTrack(timestamp))
            track.last_pose = timestamp

            if tilt < 28 and shape < 0.78:
                track.upright_at = timestamp
                track.down_since = None
                track.down_samples = 0
                track.label = ""
                continue

            if track.label == "Possible fall":
                row["fall_overlay"] = track.label
                continue

            recently_upright = (
                track.upright_at is not None
                and timestamp - track.upright_at <= 3.0
            )
            down = tilt >= 60 and shape >= 1.0

            if down and (recently_upright or track.down_since is not None):
                if track.down_since is None:
                    track.down_since = timestamp

                track.down_samples += 1
                track.label = "Tilting"

                if (
                    track.down_samples >= 3
                    and timestamp - track.down_since >= self.minimum_seconds
                ):
                    track.label = "Possible fall"
                    events.append({
                        "event_id": uuid4().hex,
                        "category": "Possible fall",
                        "seconds": round(track.down_since, 3),
                        "description": (
                            "A person was upright, then went sideways and stayed down "
                            "for several camera checks. Review the footage."
                        ),
                        "review": "Needs review",
                    })
            else:
                track.down_since = None
                track.down_samples = 0
                track.label = (
                    "Tilting" if recently_upright and tilt >= 30 and shape >= 0.6
                    else ""
                )

            if track.label:
                row["fall_overlay"] = track.label

        return events


class RecordedDropReview:
    """Review fast visible drops, including short drops after a pose tilt."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.previous = None
        self.upright = None
        self.tilt_at = None
        self.down_at = None

    @staticmethod
    def duplicate(first, second):
        x1, y1, x2, y2 = first["box"]
        a1, b1, a2, b2 = second["box"]
        overlap_width = max(0, min(x2, a2) - max(x1, a1))
        overlap_height = max(0, min(y2, b2) - max(y1, b1))
        overlap = overlap_width * overlap_height

        smaller = min((x2 - x1) * (y2 - y1), (a2 - a1) * (b2 - b1))
        larger = max((x2 - x1) * (y2 - y1), (a2 - a1) * (b2 - b1))
        return smaller > 0 and smaller >= 0.45 * larger and overlap >= 0.80 * smaller

    def update(self, people, timestamp):
        visible = sorted(
            (row for row in people if row["confidence"] >= 0.20),
            key=lambda row: (row["id"] is not None, row["confidence"]),
            reverse=True,
        )

        if not visible:
            if self.previous and timestamp - self.previous[0] > 0.35:
                self.clear()
            return None

        row = visible[0]
        if row["id"] is None or any(
            not self.duplicate(row, other) for other in visible[1:]
        ):
            self.clear()
            return None

        x1, y1, x2, y2 = row["box"]
        height = max(1, y2 - y1)
        ratio = (x2 - x1) / height
        center = ((x1 + x2) / 2, (y1 + y2) / 2)
        previous = self.previous

        if previous:
            previous_time, previous_center, previous_height, _ = previous
            nearby = hypot(
                center[0] - previous_center[0],
                center[1] - previous_center[1],
            ) <= 0.65 * max(height, previous_height)

            if not nearby or timestamp - previous_time > 0.35:
                self.clear()
                previous = None

        self.previous = (timestamp, center, height, ratio)

        if row.get("fall_overlay") == "Possible fall":
            self.upright = self.tilt_at = self.down_at = None
            return None

        if row.get("fall_overlay") == "Tilting":
            self.tilt_at = timestamp

        if ratio <= 0.70 and height >= 45 and row["confidence"] >= 0.35:
            if previous and previous[3] <= 0.70:
                original = self.upright
                if (
                    original is None
                    or timestamp - original[0] > 1.1
                    or height >= 0.90 * original[3]
                ):
                    self.upright = (timestamp, y1, center[1], height)

            self.down_at = None
            return None

        if self.upright is None:
            return None

        upright_time, upright_top, upright_center_y, upright_height = self.upright

        if timestamp - upright_time > 1.1:
            self.upright = self.down_at = None
            return None

        down = (
            ratio >= 1.08
            and height <= 0.86 * upright_height
            and y1 - upright_top >= 0.18 * upright_height
            and center[1] - upright_center_y >= 0.06 * upright_height
        )

        if not down:
            self.down_at = None
            return None

        recent_tilt = self.tilt_at is not None and timestamp - self.tilt_at <= 0.65

        if self.down_at is None:
            self.down_at = timestamp
            if not recent_tilt or row["confidence"] < 0.45:
                return None
        elif timestamp <= self.down_at:
            return None

        start = self.down_at
        self.upright = self.tilt_at = self.down_at = None
        return row, start


class LiveInteractionReview:
    """Find localized changes between tracked people in sampled live frames."""

    def __init__(self):
        self.motion = LiveMotion(sensitivity=90)
        self.previous_pairs = {}
        self.recent_shifts = {}
        self.last_movement = float("-inf")
        self.last_fight = float("-inf")

    def update(self, frame, people, timestamp, pose_fight):
        motion = self.motion.measure(frame)
        tracks = {
            row["id"]: row["box"] for row in people
            if row["id"] is not None and row["box"][3] - row["box"][1] >= 30
        }

        previous_pairs = self.previous_pairs
        self.previous_pairs = {}
        self.recent_shifts = {
            pair: shift for pair, shift in self.recent_shifts.items()
            if timestamp - shift[0] <= 2.5 and all(key in tracks for key in pair)
        }

        if pose_fight:
            self.last_fight = timestamp
            self.last_movement = timestamp
        if motion.scene_change:
            self.recent_shifts.clear()
            return []

        centers = [
            ((left + right) / 2, (top + bottom) / 2)
            for left, top, right, bottom in motion.boxes
        ]

        localized = False
        sharp_reversal = False

        for first, second in combinations(sorted(tracks), 2):
            a, b = tracks[first], tracks[second]
            a_height, b_height = a[3] - a[1], b[3] - b[1]
            scale = min(a_height, b_height)

            separation = hypot(
                (a[0] + a[2] - b[0] - b[2]) / 2,
                (a[1] + a[3] - b[1] - b[3]) / 2,
            )
            if not 0.12 * scale <= separation <= 0.85 * scale:
                continue

            pair = (first, second)
            self.previous_pairs[pair] = (timestamp, separation)

            padding = 0.22 * scale
            left = max(a[0], b[0]) - padding
            right = min(a[2], b[2]) + padding
            top = max(a[1] + 0.12 * a_height, b[1] + 0.12 * b_height)
            bottom = min(a[1] + 0.72 * a_height, b[1] + 0.72 * b_height)

            if not any(left <= x <= right and top <= y <= bottom for x, y in centers):
                continue

            localized = True
            previous = previous_pairs.get(pair)
            if previous is None:
                continue

            elapsed = timestamp - previous[0]
            change = (separation - previous[1]) / scale
            if not 0 < elapsed <= 2.0 or abs(change) < max(0.05, 0.12 * elapsed):
                continue

            earlier = self.recent_shifts.get(pair)
            if earlier is not None and change * earlier[1] < 0:
                sharp_reversal = True
            self.recent_shifts[pair] = (timestamp, change)

        if sharp_reversal and timestamp - self.last_fight >= 8.0:
            self.last_fight = timestamp
            self.last_movement = timestamp
            category = "Possible fight"
            description = (
                "The camera detected movement between people as they moved closer together "
                "and then apart, or the reverse. Review the footage to see what happened."
            )
        elif localized and timestamp - self.last_movement >= 5.0:
            self.last_movement = timestamp
            category = "Movement between people"
            description = "The camera picked up movement in the space between two nearby people."
        else:
            return []

        return [{
            "event_id": uuid4().hex,
            "category": category,
            "seconds": round(timestamp, 3),
            "description": description,
            "review": "Needs review",
        }]


class FrameVision:
    """Shared frame analysis for recorded jobs and continuous live sessions."""

    def __init__(self, settings, *, live=False):
        self.cfg = validate(settings)
        self.live = live
        self.reset_tracking()
        self.models = Models(self.cfg)
        self.last = None

    def reset_tracking(self):
        c = self.cfg
        previous = getattr(self, "room", None)
        self.tracking = Tracks(c["tracking"], c["confidence"])
        self.poses = {}
        self.activities = Activities(c)

        # Use the same fall review in both analysis modes.
        self.events = Events({**c, "flag_falls": False})
        self.fall_review = LiveFallReview(c["fall_seconds"])
        if not self.live:
            self.recorded_drop_review = RecordedDropReview()
        if self.live:
            self.interaction_review = LiveInteractionReview()

        self.room = Occupancy(c)
        if previous is not None:
            self.room.estimate = previous.estimate
            self.room.entries = previous.entries
            self.room.exits = previous.exits

    def analyze_frame(self, frame, canvas, timestamp, index):
        height, width = frame.shape[:2]
        c = self.cfg
        result, poses = self.models.detect(frame)
        rows = self.tracking.update(result, index, timestamp)
        pose.associate(rows, poses, self.poses, c["keypoint_confidence"])
        people = [row for row in rows if row["label"] == "person"]

        for row in people:
            self.activities.update(row)
            if row["id"] is not None:
                self.tracking.history[row["id"]]["activity"] = row["activity"]

        self.room.update(people, timestamp, width, height)
        new_events = self.events.update(
            rows, self.room.estimate, timestamp, visible_fallback=self.live
        )

        if c["flag_falls"]:
            falls = self.fall_review.update(people, timestamp)
            new_events.extend(falls)
            if not self.live:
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
                        self.events.events.append(event)

        if self.live:

            pose_fight = any(event["category"] == "Possible fight" for event in new_events)
            new_events.extend(
                self.interaction_review.update(frame, people, timestamp, pose_fight)
            )

        self.last = {
            "seconds": timestamp,
            "people": len(people),
            "objects": len(rows) - len(people),
            "estimate": self.room.estimate,
            "entries": self.room.entries,
            "exits": self.room.exits,
            "active": sum(
                row["activity"] in ("Walking", "Running", "Bending") for row in people
            ),
            "pixels": round(sum(row["displacement"] for row in people), 2),
        }

        if self.room.samples % 120 == 0:
            transient = [
                self.poses,
                self.activities.memory,
                self.tracking.previous,
                self.room.sides,
                self.room.last,
            ]
            if self.live:
                transient.append(self.tracking.history)
            for memory in transient:
                for key in memory.keys() - self.tracking.live:
                    del memory[key]

        if self.live:
            self.activities.history.clear()
            self.events.events.clear()
            self.room.crossings.clear()

        if c["blur_faces"]:
            blur_heads(canvas, people)

        self.room.draw(canvas)
        for row in rows:
            self.draw(canvas, row)

        cv2.putText(
            canvas, f"Visible: {len(people)}", (12, height - 15),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (100, 245, 130), 2,
        )
        return rows, people, new_events

    def close(self):
        self.models.close()

    def draw(self, canvas, row):
        c = self.cfg
        track_id = row["id"]
        fall_label = row.get("fall_overlay")
        color = {
            "Gold": (55, 194, 245),
            "Mint": (127, 230, 95),
            "Blue": (255, 180, 75),
        }[c["box_color"]]

        if fall_label == "Possible fall":
            color = (60, 65, 245)
        elif fall_label:
            color = (55, 180, 255)

        x, y, x2, y2 = row["box"]

        if c["boxes"]:
            cv2.rectangle(
                canvas, (x, y), (x2, y2), color,
                3 if fall_label else 2, cv2.LINE_AA,
            )

        parts = []
        if fall_label:
            parts.append("Falling" if fall_label == "Tilting" else fall_label)
        elif c["labels"]:
            parts.append(row["label"])

        if c["scores"]:
            parts.append(f'{row["confidence"]:.0%}')

        if track_id is not None:
            if c["track_ids"]:
                parts.append(f"#{track_id}")
            path = self.tracking.history[track_id]["path"]
            if c["trails"] and len(path) > 1:
                cv2.polylines(
                    canvas, [np.int32([point[1:] for point in path[-30:]])],
                    False, color, 2,
                )

        if c["posture"] and "activity" in row and not fall_label:
            parts.append(row["activity"])

        points = row.get("points")
        if points and fall_label:
            if c["skeleton"]:
                for first, second in pose.EDGES:
                    if points[first] and points[second]:
                        cv2.line(
                            canvas, tuple(points[first][:2]), tuple(points[second][:2]),
                            color, 2, cv2.LINE_AA,
                        )
            if c["keypoints"]:
                for point in points:
                    if point:
                        cv2.circle(canvas, tuple(point[:2]), 3, color, -1)
        elif points:
            pose.draw(canvas, points, c)

        if parts:
            label = " ".join(parts)
            width = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)[0][0] + 8
            x = max(0, min(x, canvas.shape[1] - width))
            y = max(21, y)
            cv2.rectangle(canvas, (x, y - 21), (x + width, y), color, -1)
            cv2.putText(
                canvas, label, (x + 4, y - 6),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, (15, 15, 15), 1, cv2.LINE_AA,
            )


class Vision(FrameVision):
    """Record full detection history and evidence for a saved clip."""

    def __init__(self, folder, settings):
        super().__init__(settings)
        self.folder = folder
        self.density = Movement()
        self.counts = Counter()
        self.categories = Counter()
        self.timeline = []
        self.stride = 1

        try:
            self.file = (folder / "detections.csv").open("w", newline="", encoding="utf8")
            self.writer = csv.DictWriter(self.file, fieldnames=FIELDS, extrasaction="ignore")
            self.writer.writeheader()
        except OSError:
            if hasattr(self, "file"):
                self.file.close()
            super().close()
            raise

    def analyze(self, frame, canvas, timestamp, index):
        rows, people, new_events = self.analyze_frame(frame, canvas, timestamp, index)
        height, width = frame.shape[:2]
        self.density.update(people, width, height)
        self.counts.update(row["activity"] for row in people)
        self.categories.update(row["label"] for row in rows if row["label"] != "person")

        if (self.room.samples - 1) % self.stride == 0:
            self.timeline.append(self.last)
        if len(self.timeline) >= 8000:
            self.timeline = self.timeline[::2]
            self.stride *= 2

        for row in rows:
            self.writer.writerow({**row, "points": json.dumps(row.get("points", []))})

        if self.cfg["evidence"]:
            for event in new_events:
                if cv2.imwrite(str(self.folder / (event["event_id"] + ".jpg")), canvas):
                    event["evidence"] = True

    def summary(self):
        room = self.room
        if self.timeline[-1] is not self.last:
            self.timeline.append(self.last)

        tracks = list(self.tracking.history.values())
        return dict(
            timeline=self.timeline,
            tracks=tracks,
            activities=dict(self.counts),
            activity_history=self.activities.history,
            crossings=room.crossings,
            events=self.events.events,
            peak=room.peak,
            average=round(room.total / room.samples, 2),
            latest=self.timeline[-1]["people"],
            estimated=room.estimate,
            entries=room.entries,
            exits=room.exits,
            estimated_peak=room.estimate_peak if room.estimate is not None else None,
            estimated_average=(
                round(room.estimate_total / room.samples, 2)
                if room.estimate is not None else None
            ),
            objects=dict(self.categories),
            density=self.density.summary(),
            settings=self.cfg,
            person_tracks=sum(track["label"] == "person" for track in tracks),
            **self.models.info,
        )

    def close(self):
        self.file.close()
        super().close()