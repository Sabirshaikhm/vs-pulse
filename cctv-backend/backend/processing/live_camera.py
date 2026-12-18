"""Own the live feed, pair overlays with their source frame, and publish telemetry."""

from collections import Counter, deque
from dataclasses import dataclass
import logging
import os
import secrets
import threading
import time
from urllib.parse import urlsplit
from uuid import uuid4

import cv2
import numpy as np
from dotenv import dotenv_values

from backend import config_manager
from backend.ai.options import validate
from backend.processing import jobs
from backend.processing.live_motion import LiveMotion, Motion
from backend.processing.usb_camera import USBCameraUnavailable, usb_camera_urls
from backend.storage import live_store
from backend.storage.live_recording import AnnotatedRecording
from backend.vision import FrameVision

OWNER_TIMEOUT = 90
FRAME_INTERVAL = 1 / 15
LIVE_MAX_SIDE = 960
JPEG_OPTIONS = [cv2.IMWRITE_JPEG_QUALITY, 80]
GOLD = (161, 195, 237)

_lock = threading.Lock()
_session = None


def camera_source():
    settings = dotenv_values(config_manager.BASE_DIR / ".env", interpolate=False)
    source = (os.getenv("VISIONPULSE_CAMERA_SOURCE", settings.get("VISIONPULSE_CAMERA_SOURCE")) or "").strip()
    legacy = (os.getenv("VISIONPULSE_CAMERA_SNAPSHOT_URL",
                        settings.get("VISIONPULSE_CAMERA_SNAPSHOT_URL")) or "").strip()
    source = source or legacy
    if source.casefold() == "usb":
        return "usb", "Android USB tether camera"
    if source.isascii() and source.isdecimal() and len(source) <= 2:
        return int(source), f"USB camera {source}"

    try:
        url = urlsplit(source)
        _ = url.port
        if url.scheme in {"rtsp", "rtsps", "http", "https"} and url.hostname and not url.fragment:
            if any(char.isspace() or ord(char) < 32 for char in source):
                raise ValueError
            if url.scheme in {"http", "https"} and url.path.endswith("/shot.jpg"):
                url = url._replace(path=url.path.removesuffix("/shot.jpg") + "/video")
            return url.geturl(), "RTSP camera" if url.scheme in {"rtsp", "rtsps"} else "HTTP camera"
    except ValueError:
        pass
    raise ValueError("Set VISIONPULSE_CAMERA_SOURCE to a webcam index or a camera HTTP/RTSP stream.")


def open_camera(source):
    if source == "usb":
        for url in usb_camera_urls():
            camera = open_camera(url)
            if camera.isOpened():
                return camera
            camera.release()
        raise USBCameraUnavailable(
            "USB tether is connected, but the phone stream could not open. Start IP Webcam and check its port."
        )

    if isinstance(source, int):
        if os.name == "nt":
            camera = cv2.VideoCapture(source, cv2.CAP_DSHOW)
            if camera.isOpened():
                return camera
            camera.release()
        return cv2.VideoCapture(source)

    return cv2.VideoCapture(
        source, cv2.CAP_FFMPEG,
        [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 4000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000],
    )


@dataclass(frozen=True)
class Captured:
    index: int
    generation: int
    elapsed: float
    image: np.ndarray
    motion: Motion


class CameraSession:
    def __init__(self, owner, source, label, settings, record=False):
        self.owner = owner
        self.source = source
        self.label = label
        self.ticket = secrets.token_urlsafe(24)
        self.session_id = uuid4().hex
        self.record_requested = record
        self.recording = None
        self.settings = settings
        self.cfg = validate({"image_size": 640, "confidence": .25, "pose_every_samples": 2,
                             **(settings.get("vision") or {})})

        self.ready = threading.Condition()
        self.stop_event = threading.Event()
        self.started = time.monotonic()
        self.last_viewed = self.started
        self.state = "connecting"
        self.message = "Opening the configured camera."
        self.latest = None
        self.motion_peak = 0.0
        self.metrics = None
        self.metrics_at = 0.0
        self.peak_people = 0
        self.trend = deque(maxlen=90)
        self.reconnections = 0
        self.output_id = 0
        self.jpeg = None
        self.capture_thread = threading.Thread(target=self.capture, name="vp-live-capture", daemon=True)
        self.detect_thread = threading.Thread(target=self.detect, name="vp-live-detection", daemon=True)

    def start(self):
        live_store.begin(self.session_id, self.label, self.cfg["detector"])
        self.capture_thread.start()
        self.detect_thread.start()

    def stop(self, message="Camera stopped.", state="stopped"):
        with self.ready:
            if self.stop_event.is_set():
                return
            self.state, self.message = state, message
            self.stop_event.set()
            self.ready.notify_all()

    def expired(self, now):
        with self.ready:
            stale = now - self.last_viewed > OWNER_TIMEOUT
        if stale:
            self.stop("Camera stopped after the dashboard disconnected.")
        return self.stop_event.is_set()

    def capture(self):
        generation = index = 0
        backoff = 1
        last_motion_alert = last_disconnect_alert = float("-inf")

        while not self.expired(time.monotonic()):
            camera = None
            received = False
            reconnect_message = "Camera feed unavailable. Retrying automatically."
            try:
                camera = open_camera(self.source)
                motion_detector = LiveMotion(self.settings["motion_sensitivity"])
                motion_started = last_high = None
                motion_alerted = False
                next_frame = 0.0

                while camera.isOpened() and not self.stop_event.is_set():
                    ok, image = camera.read()
                    now = time.monotonic()
                    if not ok or image is None or self.expired(now):
                        break

                    if now + .004 < next_frame:
                        continue

                    next_frame = max(next_frame + FRAME_INTERVAL, now + FRAME_INTERVAL / 2)
                    image = image if max(image.shape[:2]) <= LIVE_MAX_SIDE else cv2.resize(
                        image, None, fx=LIVE_MAX_SIDE / max(image.shape[:2]),
                        fy=LIVE_MAX_SIDE / max(image.shape[:2]),
                        interpolation=cv2.INTER_AREA,
                    )
                    motion = motion_detector.measure(image)

                    if not received:
                        received = True
                        generation += 1
                        backoff = 1

                    index += 1
                    with self.ready:
                        if self.stop_event.is_set():
                            return
                        if self.state in {"connecting", "reconnecting"}:
                            self.state, self.message = "analyzing", "Waiting for the first YOLO result."
                        self.reconnections = generation - 1
                        self.motion_peak = max(self.motion_peak, motion.percent)
                        self.latest = Captured(index, generation, now - self.started, image, motion)
                        self.ready.notify_all()

                    if motion.percent >= self.settings["high_motion_threshold"]:
                        if last_high is None or now - last_high > .5:
                            motion_started = now
                            motion_alerted = False
                        last_high = now
                        if not motion_alerted and now - motion_started >= .7 and now - last_motion_alert >= 15:
                            motion_alerted = True
                            last_motion_alert = now
                            if self.settings["notifications_enabled"] and self.settings["alert_on_high_motion"]:
                                live_store.add_alert(
                                    self.session_id, uuid4().hex, now - self.started, "High motion",
                                    f"Sustained motion reached {motion.percent:g}% of the camera image.",
                                )
            except USBCameraUnavailable as error:
                reconnect_message = str(error)
            except cv2.error:
                logging.warning("Live camera decoder could not read a frame")
            except Exception as exc:
                logging.error("Live capture failed (%s)", type(exc).__name__)
                self.stop("Camera capture or alert storage failed. Check the backend log.", "error")
                return
            finally:
                if camera is not None:
                    camera.release()

            with self.ready:
                if self.stop_event.is_set():
                    return
                self.state, self.message = "reconnecting", reconnect_message
                self.latest, self.jpeg, self.metrics = None, None, None
                self.output_id += 1
                self.ready.notify_all()

            now = time.monotonic()
            if received and self.settings["notifications_enabled"] and now - last_disconnect_alert >= 30:
                last_disconnect_alert = now
                try:
                    live_store.add_alert(self.session_id, uuid4().hex, now - self.started,
                                         "Camera connection lost", "No new video frames. Reconnecting.")
                except Exception as exc:
                    logging.error("Live connection alert could not be saved (%s)", type(exc).__name__)

            self.stop_event.wait(backoff)
            backoff = min(8, backoff * 2)

    def detect(self):
        engine = bucket = None
        previous_index = generation = 0
        frame_shape = None

        try:
            engine = FrameVision(self.cfg, live=True)
            if self.record_requested:
                try:
                    self.recording = AnnotatedRecording(self.session_id)
                except (ValueError, RuntimeError):
                    logging.error("Could not initialize annotated recording")
            while not self.stop_event.is_set():
                with self.ready:
                    ready = self.ready.wait_for(
                        lambda: self.stop_event.is_set() or (
                            self.latest is not None and self.latest.index != previous_index
                        ), timeout=.5,
                    )
                    if self.stop_event.is_set():
                        break
                    if not ready:
                        continue

                    sample = self.latest
                    previous_index = sample.index
                    motion_peak, self.motion_peak = self.motion_peak, 0.0

                if generation and (sample.generation != generation or sample.image.shape != frame_shape):
                    engine.reset_tracking()

                generation, frame_shape = sample.generation, sample.image.shape
                canvas = sample.image.copy()
                rows, people, new_events = engine.analyze_frame(
                    sample.image, canvas, sample.elapsed, sample.index
                )
                elapsed = int(sample.elapsed)
                classes = Counter(row["label"] for row in rows if row["label"] != "person")
                device = engine.models.info["device"]

                if bucket is None or bucket.second != elapsed:
                    if bucket is not None:
                        live_store.save_second(self.session_id, bucket, device)
                    bucket = live_store.Second(elapsed)

                bucket.add(engine.last, classes, motion_peak)

                if self.settings["notifications_enabled"]:
                    for event in new_events:
                        live_store.add_alert(self.session_id, event["event_id"], event["seconds"],
                                             event["category"], event["description"])

                if sample.motion.scene_change:
                    motion_label = "Scene change"
                else:
                    motion_label = f"Motion {sample.motion.percent:.1f}%"
                    for x1, y1, x2, y2 in sample.motion.boxes:
                        cv2.rectangle(canvas, (x1, y1), (x2, y2), (255, 185, 80), 1)

                cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 28), (20, 17, 16), -1)
                cv2.putText(canvas, f"LIVE  |  {motion_label}  |  {len(rows)} detections",
                            (10, 19), cv2.FONT_HERSHEY_SIMPLEX, .48, GOLD, 1, cv2.LINE_AA)
                if self.recording is not None:
                    self.recording.submit(canvas, sample.elapsed)
                ok, jpeg = cv2.imencode(".jpg", canvas, JPEG_OPTIONS)

                with self.ready:
                    if self.stop_event.is_set():
                        break
                    if self.latest is None or self.latest.generation != generation:
                        continue

                    if not self.trend or self.trend[-1]["seconds"] != elapsed:
                        self.trend.append({"seconds": elapsed, "people": len(people)})
                    else:
                        self.trend[-1]["people"] = max(self.trend[-1]["people"], len(people))

                    self.peak_people = max(self.peak_people, len(people))
                    self.metrics = {
                        **engine.last, "motion": sample.motion.percent, "scene_change": sample.motion.scene_change,
                        "object_classes": dict(classes), "device": device,
                        "inference_ms": engine.models.info["inference_ms"],
                        "detections": [{k: row[k] for k in ("label", "id", "confidence", "activity")}
                                       for row in people[:80]],
                    }
                    self.metrics_at = time.monotonic()
                    self.state, self.message = "live", "Camera frames are being analyzed."

                    if ok:
                        self.jpeg = jpeg.tobytes()
                        self.output_id += 1

                    self.ready.notify_all()
        except Exception as exc:
            logging.error("Live analysis failed (%s)", type(exc).__name__)
            self.stop("YOLO or live storage failed. Verify the model weights and check the backend log.", "error")
        finally:
            if self.recording is not None:
                self.recording.finish()
            try:
                if engine is not None and bucket is not None:
                    live_store.save_second(self.session_id, bucket, engine.models.info["device"])
            except Exception as exc:
                logging.error("Final live metrics write failed (%s)", type(exc).__name__)
                self.stop("Live metrics could not be saved. Check the backend log.", "error")
            finally:
                if engine is not None:
                    engine.close()
                try:
                    live_store.finish(self.session_id, self.state)
                except Exception as exc:
                    logging.error("Live session could not be finalized (%s)", type(exc).__name__)

    def status(self):
        with self.ready:
            active = not self.stop_event.is_set()
            if active:
                self.last_viewed = time.monotonic()

            measured = active and self.metrics and time.monotonic() - self.metrics_at < 3
            return {
                "ok": active, "state": self.state, "message": self.message,
                "source": self.label, "session_id": self.session_id,
                "recording": (
                    self.recording.state if self.recording is not None
                    else ("unavailable" if self.record_requested and not active else None)
                ),
                "face_masking": self.cfg["blur_faces"],
                "stream_path": f"/live-camera/{self.ticket}" if active else None,
                "model": self.cfg["detector"], "image_size": self.cfg["image_size"],
                "confidence": self.cfg["confidence"], "reconnections": self.reconnections,
                "peak_people": self.peak_people, "metrics": self.metrics if measured else None,
                "trend": [dict(row) for row in self.trend] if measured else [],
            }


def start(owner, record=False):
    global _session
    if type(record) is not bool:
        return {"ok": False, "message": "Invalid recording option."}

    if not isinstance(owner, str) or not 16 <= len(owner) <= 128:
        return {"ok": False, "message": "Invalid camera session."}

    with _lock:
        current = _session
        if current is not None:
            if not current.stop_event.is_set():
                if current.owner == owner:
                    return current.status()
                return {"ok": False, "message": "The camera is in use by another dashboard session."}
            if current.capture_thread.is_alive() or current.detect_thread.is_alive():
                return {"ok": False, "message": "The camera is still closing. Retry in a few seconds."}

        if jobs.busy():
            return {"ok": False, "message": "Finish the recorded analysis job before starting the live camera."}

        try:
            source, label = camera_source()
            new_session = CameraSession(owner, source, label, config_manager.load_settings(), record=record)
            new_session.start()
        except ValueError as error:
            return {"ok": False, "message": str(error)}

        _session = new_session
        return new_session.status()


def is_active():
    """Keep the inference slot exclusive until both live workers have finished."""
    with _lock:
        return _session is not None and (
            not _session.stop_event.is_set()
            or _session.capture_thread.is_alive()
            or _session.detect_thread.is_alive()
        )


def frame(owner):
    with _lock:
        if _session is not None and _session.owner == owner:
            return _session.status()
    return {"ok": False, "state": "stopped", "message": "Camera is stopped."}


def stop(owner):
    with _lock:
        if _session is not None and _session.owner == owner:
            _session.stop()
    return {"ok": True}


def _serve_fast_preview(handler, current):
    """Encode the newest captured frame without waiting for AI analysis."""
    last_index = -1
    handler.connection.settimeout(3)

    try:
        while not current.stop_event.is_set():
            with current.ready:
                changed = current.ready.wait_for(
                    lambda: current.stop_event.is_set() or (
                        current.latest.index if current.latest is not None else None
                    ) != last_index,
                    timeout=1.0,
                )
                if current.stop_event.is_set():
                    break
                if not changed:
                    continue

                sample = current.latest
                metrics = current.metrics
                last_index = sample.index if sample is not None else None

            if sample is None:
                canvas = np.full((180, 640, 3), 24, dtype=np.uint8)
                label = "Waiting for camera frames..."
                text_y = 96
            else:
                canvas = sample.image.copy()
                text_y = 20
                motion = sample.motion
                label = "Scene change" if motion.scene_change else f"Motion {motion.percent:.1f}%"

                for x1, y1, x2, y2 in motion.boxes:
                    cv2.rectangle(canvas, (x1, y1), (x2, y2), (255, 185, 80), 1)

                if metrics is not None:
                    age = sample.elapsed - metrics["seconds"]
                    if 0 <= age <= 1.5:
                        label += f"  |  Latest AI count: {metrics['people']}"

                cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 28), (20, 17, 16), -1)

            cv2.putText(canvas, label, (10, text_y), cv2.FONT_HERSHEY_SIMPLEX,
                        .48, GOLD, 1, cv2.LINE_AA)
            ok, jpeg = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 68])
            if not ok:
                continue

            payload = jpeg.tobytes()
            header = (
                "--vpframe\r\n"
                "Content-Type: image/jpeg\r\n"
                f"Content-Length: {len(payload)}\r\n\r\n"
            )
            handler.wfile.write(header.encode("ascii") + payload + b"\r\n")
    except OSError:
        return


def serve(handler, ticket, *, preview=False):
    with _lock:
        current = _session
        valid = current is not None and not current.stop_event.is_set() and secrets.compare_digest(ticket, current.ticket)

    if not valid:
        handler.reply(404)
        return

    handler.send_response(200)
    handler.send_header("Content-Type", "multipart/x-mixed-replace; boundary=vpframe")
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()

    if preview and not current.cfg["blur_faces"]:
        return _serve_fast_preview(handler, current)

    last_id = -1
    try:
        while not current.stop_event.is_set():
            with current.ready:
                ready = current.ready.wait_for(
                    lambda: current.stop_event.is_set() or current.output_id != last_id,
                    timeout=1.0,
                )
                if current.stop_event.is_set():
                    break
                if not ready:
                    continue

                last_id, payload = current.output_id, current.jpeg

            if payload is None:
                blank = np.full((180, 640, 3), 24, dtype=np.uint8)
                cv2.putText(blank, "Waiting for annotated camera frames...", (27, 95),
                            cv2.FONT_HERSHEY_SIMPLEX, .7, GOLD, 1, cv2.LINE_AA)
                ok, jpeg = cv2.imencode(".jpg", blank, JPEG_OPTIONS)
                if not ok:
                    continue

                payload = jpeg.tobytes()

            header = f"--vpframe\r\nContent-Type: image/jpeg\r\nContent-Length: {len(payload)}\r\n\r\n"
            handler.wfile.write(header.encode("ascii") + payload + b"\r\n")
    except OSError:
        pass