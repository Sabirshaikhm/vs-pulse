"""Streamlit client for the local VisionPulse service."""
import json
import os
import subprocess
import sys
import threading
import time
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pandas as pd
import requests

_startup_lock = threading.Lock()
_worker = None


def local_origin():
    port = int(os.getenv("VISIONPULSE_PORT", "8765"))
    return f"http://127.0.0.1:{port}"


def bridge_enabled():
    return bool(os.getenv("RENDER_EXTERNAL_URL") and os.getenv("VISIONPULSE_CAMERA_KEY", "").strip())


def media_origin(camera=False):
    public_url = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    if public_url:
        return public_url + ("/_vp/camera" if camera and bridge_enabled() else "/_vp/media")
    return local_origin()


def post(operation, **options):
    origin = local_origin()
    headers = {"X-VisionPulse": "1", **options.pop("headers", {})}
    short_request = operation in {"health", "api.version"} or operation.startswith("live_camera.")
    if bridge_enabled():
        payload = options.get("json", [])
        ticket = operation == "media.ticket" and payload and payload[0] and str(payload[0][0]).startswith("live_")
        if operation.startswith("live_camera.") or ticket:
            origin = "http://127.0.0.1:8770/internal"
            headers["Authorization"] = "Bearer " + os.environ["VISIONPULSE_CAMERA_KEY"].strip()
            short_request = True

    with requests.Session() as client:
        client.trust_env = False  # Keep loopback traffic off system proxies.
        return client.post(f"{origin}/{operation}", headers=headers,
                           timeout=(2, 8) if short_request else (5, 3600),
                           stream=True, allow_redirects=False, **options)


def receive(response, callback=None):
    with response:
        response.raise_for_status()
        for line in response.iter_lines(chunk_size=None if callback is None else 128):
            event = json.loads(line)
            if "progress" in event:
                if callback:
                    callback(*event["progress"])
            elif "table" in event:
                return pd.DataFrame(**event["table"])
            elif "result" in event:
                return event["result"]
            else:
                raise RuntimeError(event["error"])
    raise ConnectionError("Backend closed without a result")


def call(operation, *args, progress_callback=None, **kwargs):
    return receive(post(operation, json=[args, kwargs]), progress_callback)


def _online():
    try:
        if call("health") is not True:
            raise ConnectionError("Unexpected response from the local API.")
        try:
            version = call("api.version")
        except requests.HTTPError as exc:
            if exc.response.status_code != 404:
                raise
            version = None
        if version != 2:
            raise ConnectionError("An older backend is using this port. Restart it from the updated cctv-backend folder.")
        return True
    except requests.exceptions.ConnectionError:
        return False
    except (requests.RequestException, ValueError, RuntimeError, KeyError) as exc:
        raise ConnectionError("The local API did not return a valid health response.") from exc


def check_connection():
    """Reuse an existing service or launch the sibling backend once on demand."""
    global _worker
    if _online():
        return
    with _startup_lock:
        if _online():
            return
        root = Path(__file__).resolve().parents[2]
        backend = root / "cctv-backend"
        if not (backend / "backend" / "api.py").is_file():
            raise ConnectionError("Start python -m backend.api in your backend folder, then retry.")
        executable = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        python = next((p for p in (backend / ".venv" / executable, root / ".venv" / executable)
                       if p.is_file()), sys.executable)
        if _worker is None or _worker.poll() is not None:
            try:
                _worker = subprocess.Popen(
                    [str(python), "-m", "backend.api"], cwd=backend,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                raise ConnectionError("Could not start the local backend. Check the Python environment.") from exc
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            time.sleep(.4)
            if _online():
                return
            if _worker.poll() is not None:
                raise ConnectionError("Backend exited. Run python -m backend.api in cctv-backend to see the startup error.")
        raise ConnectionError("Backend is still starting. Retry in a few seconds.")


def upload(filename, payload):
    return receive(post("upload", data=payload, headers={"X-Filename": quote(filename)}))


def local_url(identifier,kind,download=False):
    path = call("media.ticket",identifier,kind,download)
    origin = media_origin(camera=identifier.startswith("live_"))
    return origin + path if path else None


def media(video, kind):
    with post("media", json=[[video["video_id"], kind], {}]) as response:
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.content or None



analytics = SimpleNamespace(
    get_activity_timeline=partial(call, "analytics.get_activity_timeline"),
    get_brightness_analysis=partial(call, "analytics.get_brightness_analysis"),
    get_motion_event_distribution=partial(call, "analytics.get_motion_event_distribution"),
    get_motion_over_time=partial(call, "analytics.get_motion_over_time"),
    get_overview_kpis=partial(call, "analytics.get_overview_kpis"),
    get_processing_history=partial(call, "analytics.get_processing_history"),
    get_processing_statistics=partial(call, "analytics.get_processing_statistics"),
    get_video_duration_comparison=partial(call, "analytics.get_video_duration_comparison"),
)

config_manager = SimpleNamespace(
    clear_storage_directories=partial(call, "config_manager.clear_storage_directories"),
    load_app_state=partial(call, "config_manager.load_app_state"),
    load_settings=partial(call, "config_manager.load_settings"),
    reset_settings=partial(call, "config_manager.reset_settings"),
    resolutions=partial(call, "config_manager.resolutions"),
    save_app_state=partial(call, "config_manager.save_app_state"),
    save_settings=partial(call, "config_manager.save_settings"),
    utc_now_iso=partial(call, "config_manager.utc_now_iso"),
)

data_manager = SimpleNamespace(
    delete_video=partial(call, "data_manager.delete_video"),
    get_video=partial(call, "data_manager.get_video"),
    list_videos=partial(call, "data_manager.list_videos"),
    load_csv=partial(call, "data_manager.load_csv"),
    load_processing_summary_json=partial(call, "data_manager.load_processing_summary_json"),
    reset_all_csvs=partial(call, "data_manager.reset_all_csvs"),
)

notification_manager = SimpleNamespace(
    add_notification=partial(call, "notification_manager.add_notification"),
    categories=partial(call, "notification_manager.categories"),
    clear_notifications=partial(call, "notification_manager.clear_notifications"),
    get_notifications=partial(call, "notification_manager.get_notifications"),
    get_unread_count=partial(call, "notification_manager.get_unread_count"),
    mark_all_as_read=partial(call, "notification_manager.mark_all_as_read"),
    mark_as_read=partial(call, "notification_manager.mark_as_read"),
)

report_generator = SimpleNamespace(
    answer_rule_based_question=partial(call, "report_generator.answer_rule_based_question"),
    build_rule_based_report=partial(call, "report_generator.build_rule_based_report"),
    export_report_csv=partial(call, "report_generator.export_report_csv"),
    export_report_json=partial(call, "report_generator.export_report_json"),
)

video_processor = SimpleNamespace(
    process_video=partial(call, "video_processor.process_video"),
)
