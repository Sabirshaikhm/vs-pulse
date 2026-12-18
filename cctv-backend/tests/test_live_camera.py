"""Regression coverage for live inference, reconnects, and persisted reports."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
from uuid import uuid4

import cv2
import numpy as np
import pytest
import requests

from backend import api, config_manager
from backend.processing import live_camera
from backend.processing.live_motion import LiveMotion
from backend.storage import live_store


def wait_for(check, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(.12)
    raise AssertionError("Timed out waiting for live camera state")


def test_motion_distinguishes_objects_from_lighting_changes():
    detector = LiveMotion(60)
    still = np.full((240, 320, 3), 30, dtype=np.uint8)
    assert detector.measure(still).percent == 0
    assert detector.measure(still).percent == 0
    moving = still.copy()
    moving[55:125, 85:145] = 220
    result = detector.measure(moving)
    assert result.percent > 4
    assert result.boxes
    assert detector.measure(moving).percent == 0
    exposure = detector.measure(cv2.add(moving, (50, 50, 50, 0)))
    assert exposure.scene_change and exposure.percent == 0


def test_live_report_has_sample_weighted_average_and_peaks(isolated_data_dir):
    from collections import Counter

    live_store.begin("session", "USB camera", "yolo11n.pt")
    empty = live_store.report("session")
    assert empty["totals"]["samples"] == 0
    assert empty["totals"]["peak_people"] is None

    first = live_store.Second(1)
    first.add({"people": 1, "objects": 1, "estimate": None}, Counter(bus=1), 0.0)
    first.add({"people": 4, "objects": 2, "estimate": None}, Counter(bus=1, chair=1), 4.2)
    live_store.save_second("session", first, "cpu")

    second = live_store.Second(4)
    second.add({"people": 7, "objects": 1, "estimate": None}, Counter(bus=1), 2.5)
    live_store.save_second("session", second, "cpu")
    live_store.add_alert("session", "alert", 4.5, "High motion", "Review the scene.")
    assert live_store.acknowledge("alert")
    assert not live_store.acknowledge("alert")
    assert live_store.alerts(True)["unread"] == 0
    assert not live_store.alerts(True)["items"]
    live_store.finish("session", "stopped")

    report = live_store.report("session")
    assert report["totals"]["mean_people"] == 4
    assert report["totals"]["peak_people"] == 7
    assert report["totals"]["peak_motion"] == 4.2
    assert report["objects"] == {"bus": 1, "chair": 1}
    assert report["alert_counts"] == {"High motion": 1}
    assert report["alerts"][0]["acknowledged_at"]
    assert [sample["seconds"] for sample in report["timeline"]] == [1, 4]


def test_http_camera_yolo_alerts_and_reconnect(isolated_data_dir, monkeypatch):
    from ultralytics.utils import ASSETS

    image = cv2.imread(str(ASSETS / "bus.jpg"))
    if image is None:
        pytest.skip("Requires the Ultralytics bus.jpg test fixture")
    keep_open = threading.Event()
    keep_open.set()
    jpeg = cv2.imencode(".jpg", cv2.resize(image, (480, 640)))[1].tobytes()
    part = (f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n".encode()
            + jpeg + b"\r\n")

    class MockCamera(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != "/video" or not keep_open.is_set():
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            try:
                while keep_open.is_set():
                    self.wfile.write(part)
                    time.sleep(.10)
            except OSError:
                pass

    settings = config_manager.load_settings()
    settings["vision"] = {"device": "CPU", "detector": "yolo11s.pt", "occupancy_limit": 1, "pose": True}
    config_manager.save_settings(settings)
    owner = uuid4().hex
    with ThreadingHTTPServer(("127.0.0.1", 0), MockCamera) as source, \
            api.HTTPServer(("127.0.0.1", 0), api.Handler) as server:
        monkeypatch.setenv("VISIONPULSE_CAMERA_SOURCE", f"http://127.0.0.1:{source.server_port}/shot.jpg")
        monkeypatch.setattr(live_camera, "_session", None)
        for service in (source, server):
            threading.Thread(target=service.serve_forever, daemon=True).start()

        base = f"http://127.0.0.1:{server.server_port}"

        def call(operation, *args):
            response = requests.post(
                f"{base}/{operation}", json=[args, {}], headers={"X-VisionPulse": "1"}, timeout=8
            )
            response.raise_for_status()
            return response.json()["result"]

        def camera_metrics():
            return call("live_camera.frame", owner).get("metrics")

        try:
            started = call("live_camera.start", owner)
            assert started["ok"] and started["model"] == "yolo11s.pt", started
            assert not call("live_camera.start", uuid4().hex)["ok"]
            assert "Stop the live camera" in call("jobs.start", "test", True, owner)["error"]
            metrics = wait_for(camera_metrics)
            assert metrics["people"] >= 2
            assert metrics["object_classes"].get("bus", 0) >= 1
            assert any(row["id"] is not None for row in metrics["detections"])
            with requests.get(base + started["stream_path"], stream=True, timeout=8) as stream:
                assert stream.headers["Content-Type"].startswith("multipart/x-mixed-replace")
                first = next(stream.iter_content(4096))
                assert b"Content-Type: image/jpeg" in first and b"\xff\xd8" in first
            assert requests.get(base + "/live-camera/" + "a" * 32, timeout=3).status_code == 404
            wait_for(lambda: any(item["category"] == "Possible overcrowding"
                                 for item in call("live_camera.alerts")["items"]))

            keep_open.clear()
            wait_for(lambda: call("live_camera.frame", owner)["state"] == "reconnecting")
            assert camera_metrics() is None
            keep_open.set()
            assert wait_for(camera_metrics)["people"] >= 2
            assert call("live_camera.frame", owner)["reconnections"] >= 1

            assert call("live_camera.stop", owner)["ok"]
            wait_for(lambda: not live_camera.is_active())
            report = call("live_camera.report", started["session_id"])
            assert report["totals"]["samples"] >= 2 and report["totals"]["peak_people"] >= 2
            assert report["session"]["state"] == "stopped"
            assert report["alert_counts"]["Camera connection lost"] == 1
        finally:
            keep_open.clear()
            live_camera.stop(owner)
            wait_for(lambda: not live_camera.is_active())
            server.shutdown()
            source.shutdown()
