"""Detect events for review in live camera and recorded footage."""

from math import hypot
from uuid import uuid4

from backend.ai.collar_pull import CollarPull


PORTABLE = {
    "backpack", "handbag", "suitcase", "laptop",
    "cell phone", "bottle", "book", "cup",
}


def distance(a, b):
    return hypot(a["x"] - b["x"], a["y"] - b["y"])


def height(person):
    return max(1, person["box"][3] - person["box"][1])


class FightReview:
    """Look for repeated fast arm movements close to another tracked person."""

    def __init__(self):
        self.poses = {}
        self.signals = {}
        self.active_until = {}

    def update(self, people, t):
        self.poses = {
            key: pose for key, pose in self.poses.items()
            if t - pose[0] <= 2.0
        }
        self.signals = {
            pair: seen for pair, seen in self.signals.items()
            if t - seen <= 3.0
        }
        self.active_until = {
            key: end for key, end in self.active_until.items()
            if end >= t
        }

        current = {}
        for person in people:
            key, points = person["id"], person.get("points")
            if key is None or not points or not points[5] or not points[6]:
                continue

            left, right = points[5], points[6]
            center = ((left[0] + right[0]) / 2, (left[1] + right[1]) / 2)
            current[key] = (t, center, height(person), points[9:11])

        pairs = set()
        for actor, (_, center, size, wrists) in current.items():
            previous = self.poses.get(actor)
            if previous is None or size < 35:
                continue

            old_time, old_center, _, old_wrists = previous
            elapsed = t - old_time
            if elapsed <= 0:
                continue

            for other, (_, target, target_size, _) in current.items():
                if actor == other or target_size < 35:
                    continue

                separation = hypot(center[0] - target[0], center[1] - target[1])
                if separation > 0.75 * min(size, target_size):
                    continue

                for wrist, old_wrist in zip(wrists, old_wrists):
                    if not wrist or not old_wrist:
                        continue

                    speed = hypot(
                        (wrist[0] - center[0]) - (old_wrist[0] - old_center[0]),
                        (wrist[1] - center[1]) - (old_wrist[1] - old_center[1]),
                    ) / (elapsed * size)
                    near = hypot(wrist[0] - target[0], wrist[1] - target[1])

                    if speed >= 0.45 and near <= 0.32 * target_size:
                        pairs.add(tuple(sorted((actor, other))))
                        break

        self.poses.update(current)
        confirmed = []
        for pair in pairs:
            if pair in self.signals:
                confirmed.append(pair)
            self.signals[pair] = t

        groups = []
        for pair in sorted(confirmed):
            group = set(pair)
            for previous_group in groups[:]:
                if group & previous_group:
                    group.update(previous_group)
                    groups.remove(previous_group)
            groups.append(group)

        events = []
        for group in groups:
            already_active = any(person in self.active_until for person in group)
            self.active_until.update({person: t + 5.0 for person in group})
            if already_active:
                continue

            events.append({
                "event_id": uuid4().hex,
                "category": "Possible fight",
                "seconds": round(t, 3),
                "description": (
                    f"{len(group)} people were close together and repeated fast arm movement "
                    "was detected between them. Check the camera to confirm what happened."
                ),
                "review": "Needs review",
            })

        return events


class Events:
    def __init__(self, cfg):
        self.cfg = cfg
        self.collar_pull = CollarPull()
        self.fight_review = FightReview()
        self.events = []
        self.pending = {}
        self.upright = {}
        self.positions = {}
        self.low = set()
        self.previous = None
        self.visible = set()

    def update(self, rows, estimate, t, *, visible_fallback=False):
        cfg = self.cfg
        people = [row for row in rows if row["label"] == "person"]
        conditions = {}

        if self.previous is not None and t - self.previous > 2:
            self.pending.clear()
            self.low.clear()
            self.positions.clear()

        visible = {row["id"] for row in rows if row["id"] is not None}
        for missing in self.visible - visible:
            self.positions.pop(missing, None)
            self.low.discard(missing)
            self.upright.pop(missing, None)

        self.visible = visible
        self.previous = t
        count = (len(people) if visible_fallback else None) if estimate is None else estimate

        if cfg["flag_crowding"] and count is not None and count > cfg["occupancy_limit"]:
            reason = "Visible count" if estimate is None else "Doorway estimate"
            conditions["Overcrowding", 0] = (
                1.0 if visible_fallback else 0,
                f"{reason} exceeds the configured limit of {cfg['occupancy_limit']} people.",
            )

        for person in people:
            track_id = person["id"]
            if track_id is None:
                continue

            if cfg["flag_inactivity"] and person.get("still_s", 0) >= cfg["inactivity_seconds"]:
                conditions["Inactivity", track_id] = (
                    0,
                    f"Track {track_id} has limited image movement.",
                )

            torso = person.get("torso")
            if torso is not None and torso < 30:
                self.upright[track_id] = (t, person["y"], height(person))
                self.low.discard(track_id)

            if cfg["flag_falls"] and torso is not None and torso > 62 and track_id in self.upright:
                upright_time, upright_y, upright_height = self.upright[track_id]
                if t - upright_time <= 1.3 and person["y"] - upright_y > 0.24 * upright_height:
                    self.low.add(track_id)
                if track_id in self.low and person["y"] - upright_y > 0.2 * upright_height:
                    conditions["Fall", track_id] = (
                        cfg["fall_seconds"],
                        f"Track {track_id} dropped rapidly and stayed horizontal.",
                    )
            elif torso is not None:
                self.low.discard(track_id)

            if cfg["flag_groups"]:
                near = [
                    other for other in people
                    if other["id"] is not None
                    and distance(person, other) <= 0.7 * min(height(person), height(other))
                ]
                if len(near) >= cfg["group_size"]:
                    group = tuple(sorted(other["id"] for other in near))
                    conditions["Gathering", group] = (
                        cfg["group_seconds"],
                        "Several tracks remain close in the image.",
                    )

        groups = [key for key in conditions if key[0] == "Gathering"]
        claimed = set()
        for key in sorted(groups, key=lambda item: -len(item[1])):
            if claimed.intersection(key[1]):
                del conditions[key]
            else:
                claimed.update(key[1])

        if cfg["flag_unattended"] and (not cfg["classes"] or "person" in cfg["classes"]):
            for obj in rows:
                track_id = obj["id"]
                if track_id is None or obj["label"] not in PORTABLE:
                    continue

                if any(distance(person, obj) < 0.9 * height(person) for person in people):
                    self.positions.pop(track_id, None)
                    continue

                origin = self.positions.setdefault(track_id, obj)
                if distance(obj, origin) > max(6, 0.2 * height(obj)):
                    self.positions[track_id] = obj
                    self.pending.pop(("Unattended object", track_id), None)

                conditions["Unattended object", track_id] = (
                    cfg["unattended_seconds"],
                    f"{obj['label']} track {track_id} remained stationary without a nearby visible person.",
                )

        new = []
        if visible_fallback:
            new.extend(self.collar_pull.update(people, t))
            new.extend(self.fight_review.update(people, t))

        for key in list(self.pending):
            if key not in conditions:
                if key[0] == "Fall" and t - self.pending[key]["seen"] <= 0.6:
                    continue
                del self.pending[key]

        for key, (delay, description) in conditions.items():
            start = t
            if key[0] == "Inactivity":
                start -= next(person["still_s"] for person in people if person["id"] == key[1])

            item = self.pending.setdefault(key, {"start": start, "seen": t})
            item["seen"] = t
            duration = round(t - item["start"], 3)
            if duration < delay:
                continue

            if "event" not in item:
                item["event"] = {
                    "event_id": uuid4().hex,
                    "category": "Possible " + key[0].lower(),
                    "description": description,
                    "seconds": round(item["start"], 3),
                    "review": "Needs review",
                }
                self.events.append(item["event"])
                new.append(item["event"])

            threshold = delay or (cfg["inactivity_seconds"] if key[0] == "Inactivity" else 1)
            score = duration / (duration + threshold)
            if key[0] == "Overcrowding":
                score = (count - cfg["occupancy_limit"]) / max(1, count)
            item["event"].update(duration=duration, heuristic_score=round(score, 2))

        return new