"""Measure camera motion independently of YOLO class recognition."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Motion:
    percent: float = 0.0
    boxes: tuple = ()
    scene_change: bool = False


class LiveMotion:
    def __init__(self, sensitivity):
        self.threshold = max(8, round(36 - .28 * sensitivity))
        self.previous = None
        self.kernel = np.ones((3, 3), dtype=np.uint8)

    def measure(self, frame):
        height, width = frame.shape[:2]
        scale = min(1., 320 / max(height, width))
        small = cv2.resize(frame, (max(1, round(width * scale)), max(1, round(height * scale))),
                           interpolation=cv2.INTER_AREA)
        gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.int16)
        previous, self.previous = self.previous, gray
        if previous is None or previous.shape != gray.shape:
            return Motion()

        change = gray - previous
        shift = np.median(change)
        # Exposure steps can change most pixels even when nothing moves.
        if abs(shift) >= 23:
            return Motion(scene_change=True)

        mask = (abs(change - shift) >= self.threshold).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel)
        count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        areas = [row for row in stats[1:count] if row[cv2.CC_STAT_AREA] >= max(12, gray.size * .00035)]
        percent = round(100 * sum(int(row[cv2.CC_STAT_AREA]) for row in areas) / gray.size, 2)
        if percent >= 60:
            return Motion(scene_change=True)
        boxes = tuple((round(x / scale), round(y / scale), round((x + w) / scale),
                       round((y + h) / scale)) for x, y, w, h, _ in areas[:12])
        return Motion(percent, boxes)
