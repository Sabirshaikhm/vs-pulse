"""Flag a possible collar pull using already-computed person poses."""

from dataclasses import dataclass
from math import hypot
from uuid import uuid4

CATEGORY = "Possible collar pull"
MAX_CONTACT_GAP = 2.2
REPEAT_DELAY = 10.0


def midpoint(first, second):
    return ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)


@dataclass
class Contact:
    started: float
    seen: float
    lean: tuple[float, float]
    alerted: bool = False


class CollarPull:
    def __init__(self):
        self.contacts = {}
        self.last_alert = {}

    def update(self, people, timestamp):
        self.contacts = {
            key: contact
            for key, contact in self.contacts.items()
            if timestamp - contact.seen <= MAX_CONTACT_GAP
        }
        self.last_alert = {
            pair: time
            for pair, time in self.last_alert.items()
            if timestamp - time < REPEAT_DELAY
        }

        poses = {}
        for person in people:
            points = person.get("points")
            if person["id"] is None or not points or not points[5] or not points[6]:
                continue

            left, right = points[5], points[6]
            shoulders = midpoint(left, right)
            width = hypot(left[0] - right[0], left[1] - right[1])
            if width >= 12:
                poses[person["id"]] = (points, shoulders, width)

        events = []
        for actor, (actor_points, actor_shoulders, actor_width) in poses.items():
            for target, (points, shoulders, width) in poses.items():
                if actor == target or not points[11] or not points[12]:
                    continue

                dx = actor_shoulders[0] - shoulders[0]
                dy = actor_shoulders[1] - shoulders[1]
                distance = hypot(dx, dy)
                if not 0.55 * width <= distance <= 2.5 * max(width, actor_width):
                    continue

                hips = midpoint(points[11], points[12])
                lean = shoulders[0] - hips[0], shoulders[1] - hips[1]
                collar = shoulders[0], shoulders[1] - 0.1 * width
                pair = tuple(sorted((actor, target)))

                for wrist_index in (9, 10):
                    wrist = actor_points[wrist_index]
                    if wrist is None:
                        continue

                    key = actor, target, wrist_index
                    if hypot(wrist[0] - collar[0], wrist[1] - collar[1]) > 0.4 * width:
                        self.contacts.pop(key, None)
                        continue

                    contact = self.contacts.setdefault(
                        key, Contact(timestamp, timestamp, lean)
                    )
                    contact.seen = timestamp

                    if contact.alerted or pair in self.last_alert:
                        continue
                    if not 0.15 <= timestamp - contact.started <= MAX_CONTACT_GAP:
                        continue

                    toward_actor = (
                        (lean[0] - contact.lean[0]) * dx
                        + (lean[1] - contact.lean[1]) * dy
                    ) / distance
                    if toward_actor < 0.22 * width:
                        continue

                    contact.alerted = True
                    self.last_alert[pair] = timestamp
                    events.append({
                        "event_id": uuid4().hex,
                        "category": CATEGORY,
                        "description": (
                            "A wrist stayed near another person's neckline while their upper body "
                            "moved toward the first person. Review the live camera."
                        ),
                        "seconds": round(timestamp, 3),
                        "review": "Needs review",
                    })

        return events