"""Write annotated live frames to a downloadable MP4."""

import logging
import re
from queue import Empty, Full, Queue
from threading import Event, Thread

import cv2

from backend import config_manager as config


def recording_path(identifier):
    if not re.fullmatch(r"live_[a-f0-9]{32}", identifier):
        return None

    root = config.PROCESSED_DIR.resolve()
    folder = (root / "live_recordings").resolve()
    if folder.parent != root or folder.name != "live_recordings":
        return None

    return folder / f"{identifier}.mp4"


class AnnotatedRecording:
    FPS = 8

    def __init__(self, session_id):
        self.path = recording_path(f"live_{session_id}")
        if self.path is None:
            raise ValueError("Invalid recording path.")

        self.state = "recording"
        self.frames = Queue(maxsize=3)
        self.stop = Event()
        Thread(target=self.write, name="vp-recording", daemon=True).start()

    def submit(self, frame, timestamp):
        if self.state != "recording":
            return

        try:
            self.frames.put_nowait((frame, timestamp))
        except Full:
            pass

    def finish(self):
        if self.state == "recording":
            self.state = "saving"
        self.stop.set()

    def write(self):
        partial = self.path.with_suffix(".partial.mp4")
        writer = previous = previous_time = None
        carry = 0.0
        written = 0

        try:
            while not self.stop.is_set() or not self.frames.empty():
                try:
                    frame, timestamp = self.frames.get(timeout=0.2)
                except Empty:
                    continue

                if writer is None:
                    height, width = frame.shape[:2]
                    size = (width - width % 2, height - height % 2)
                    partial.parent.mkdir(parents=True, exist_ok=True)
                    writer = cv2.VideoWriter(
                        str(partial),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        self.FPS,
                        size,
                    )
                    if not writer.isOpened():
                        raise RuntimeError("Could not open MP4 writer.")

                if frame.shape[:2] != (size[1], size[0]):
                    frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)

                if previous_time is None:
                    writer.write(frame)
                    written = 1
                else:
                    gap = min(2.0, max(0.0, timestamp - previous_time))
                    slots = carry + gap * self.FPS
                    count = int(slots)
                    carry = slots - count

                    if count:
                        for _ in range(count - 1):
                            writer.write(previous)
                        writer.write(frame)
                        written += count

                previous, previous_time = frame, timestamp

            if writer is not None:
                writer.release()
                writer = None

            if written and partial.stat().st_size > 0:
                partial.replace(self.path)
                self.state = "ready"
            else:
                self.state = "unavailable"

        except Exception as error:
            self.state = "unavailable"
            logging.error("Annotated recording failed (%s)", type(error).__name__)

        finally:
            if writer is not None:
                writer.release()
            try:
                partial.unlink(missing_ok=True)
            except OSError:
                logging.warning("Could not remove temporary live recording")
