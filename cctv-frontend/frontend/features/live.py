"""Shared controls and readings for the local camera dashboard."""

import os
import re
from html import escape
from uuid import uuid4

import pandas as pd
import streamlit as st
import streamlit.components.v1 as html
from requests import RequestException

from frontend.api import call, local_url
from frontend.ui import navigation

API_ERRORS = (RequestException, ConnectionError, RuntimeError)
STREAM_PATH = re.compile(r"/live-camera/[A-Za-z0-9_-]{32}")
STATUS_LABELS = {
    "connecting": "Connecting",
    "analyzing": "Starting inference",
    "live": "Live",
    "reconnecting": "Reconnecting",
    "error": "Camera error",
    "stopped": "Stopped",
}


def status():
    owner = st.session_state.get("vp_live_owner")
    if owner is None:
        return {"ok": False, "state": "stopped", "message": "Camera is stopped."}
    try:
        return call("live_camera.frame", owner)
    except API_ERRORS:
        return {
            "ok": False,
            "state": "error",
            "message": "Could not reach the camera service.",
            "service_unavailable": True,
        }


def stop():
    owner = st.session_state.get("vp_live_owner")
    if owner is not None:
        call("live_camera.stop", owner)
    st.session_state.pop("vp_live_stream_path", None)


@st.fragment(run_every=10)
def keep_alive():
    current = status()
    if not current["ok"] and not current.get("service_unavailable"):
        st.session_state.pop("vp_live_stream_path", None)
        st.rerun(scope="app")


def jump(label, page, key):
    if st.button(label, key=key):
        navigation.set_page(page)
        st.rerun(scope="app")


def show_video(path):
    port = int(os.getenv("VISIONPULSE_PORT", "8765"))
    origin = f"http://127.0.0.1:{port}"
    requested_url = escape(origin + path, quote=True)
    annotated_url = escape(origin + path.removesuffix("/preview"), quote=True)

    html.html(
        f"""
        <style>
          html, body {{
            height: 100%; margin: 0; background: #0a0909;
            color: #f5e6d6; font: 14px system-ui;
          }}
          #feed {{ display: block; width: 100%; height: 100%; object-fit: contain; }}
          #message {{
            position: absolute; inset: 0; display: grid; place-items: center;
            text-align: center; padding: 20px; background: #141111;
          }}
          #mode {{
            position: absolute; bottom: 12px; left: 12px;
            padding: 6px 10px; border-radius: 8px; background: #211a16;
          }}
          [hidden] {{ display: none !important; }}
        </style>
        <img id="feed" alt="Live camera preview" referrerpolicy="no-referrer"
             data-requested="{requested_url}" data-annotated="{annotated_url}">
        <div id="message" role="status">Opening the camera feed…</div>
        <div id="mode" hidden>Annotated feed · low-delay preview unavailable</div>
        <script>
          const feed = document.getElementById("feed");
          const message = document.getElementById("message");
          const mode = document.getElementById("mode");
          let canFallBack = feed.dataset.requested !== feed.dataset.annotated;
          let usingFallback = false;
          let closing = false;

          feed.addEventListener("load", () => {{
            message.hidden = true;
            mode.hidden = !usingFallback;
          }});
          feed.addEventListener("error", () => {{
            if (closing) return;
            message.hidden = false;
            mode.hidden = true;

            if (canFallBack) {{
              canFallBack = false;
              usingFallback = true;
              message.textContent = "Opening the annotated feed…";
              feed.src = feed.dataset.annotated;
              return;
            }}

            message.textContent = "Camera preview disconnected. Stop and start the camera.";
          }});
          feed.src = feed.dataset.requested;

          window.addEventListener("pagehide", () => {{
            closing = true;
            feed.removeAttribute("src");
          }});
        </script>
        """,
        height=460,
    )


@st.fragment(run_every=2)
def show_recording_download():
    current = status()
    state = current.get("recording")
    if state == "saving":
        st.info("Finishing the MP4...")
    elif state == "unavailable":
        st.warning("No downloadable MP4 was saved for this session.")
    elif state == "ready":
        try:
            url = local_url("live_" + current["session_id"], "annotated", download=True)
        except API_ERRORS:
            st.warning("Could not load the recording link.")
        else:
            if url:
                st.link_button("Download annotated MP4", url)


def render_monitor(key):
    current = status()
    feed, controls = st.columns([2.5, 1], gap="medium")
    with feed, st.container(border=True, key=f"{key}_camera_feed"):
        st.subheader("Camera feed")
        path = current.get("stream_path")
        if current["ok"] and isinstance(path, str) and STREAM_PATH.fullmatch(path):
            if current.get("face_masking"):
                show_video(path)
                st.caption("Face masking is on. The preview uses analyzed frames.")
            else:
                exact = st.toggle("Frame-matched AI boxes", key=f"{key}_exact_boxes")
                show_video(path if exact else f"{path}/preview")
                if exact:
                    st.caption("AI boxes and labels stay aligned to the analyzed frame.")
                else:
                    st.caption("Low-delay video with motion outlines. AI counts update separately.")
        else:
            st.info(current["message"])

    with controls, st.container(border=True, key=f"{key}_camera_controls"):
        st.subheader("Camera controls")
        if current.get("recording") == "recording":
            st.caption("Recording annotated footage")
        elif current.get("recording") in {"saving", "ready", "unavailable"}:
            show_recording_download()
        if current["ok"]:
            monitor_status()
            if st.button("Stop camera", key=f"{key}_stop", icon=":material/stop_circle:"):
                try:
                    stop()
                except API_ERRORS:
                    st.error("Could not stop the camera. Retry when the backend is reachable.")
                else:
                    st.rerun()
        else:
            st.caption("Uses the webcam or CCTV source configured on the backend.")
            record = st.checkbox("Record with YOLO overlays", key=f"{key}_record")
            if st.button("Start camera", key=f"{key}_start", type="primary", icon=":material/videocam:"):
                owner = st.session_state.setdefault("vp_live_owner", uuid4().hex)
                try:
                    result = call("live_camera.start", owner, record)
                except API_ERRORS:
                    st.error("Could not start the camera. Check the backend terminal.")
                    return

                if not result["ok"]:
                    st.error(result["message"])
                    return

                path = result.get("stream_path")
                if not isinstance(path, str) or not STREAM_PATH.fullmatch(path):
                    st.error("The backend returned an invalid camera stream. Restart it with the updated project.")
                    return

                st.session_state["vp_live_stream_path"] = path
                st.rerun()


@st.fragment(run_every=2)
def monitor_status():
    current = status()
    state = current["state"]
    if state == "live" and current.get("metrics"):
        st.success(f"{current['source']} · Live")
    else:
        message = current["message"]
        if state == "live":
            message = "Waiting for a fresh YOLO result."
        st.warning(message)

    metrics = current.get("metrics")
    if metrics:
        left, right = st.columns(2)
        left.metric("People", metrics["people"])
        right.metric("Other objects", metrics["objects"])
        st.write("Scene change" if metrics["scene_change"] else f"Scene motion **{metrics['motion']:.1f}%**")
        st.caption(
            f"{current['model']} · {current['image_size']} px · {metrics['device']} · "
            f"{metrics['inference_ms']:g} ms/frame"
        )
        if metrics["object_classes"]:
            st.write(", ".join(f"{name} × {count}" for name, count in metrics["object_classes"].items()))


@st.fragment(run_every=3)
def overview():
    current = status()
    metrics = current.get("metrics") or {}
    try:
        unread = call("live_camera.alerts", False, 0)["unread"]
    except API_ERRORS:
        unread = None

    with st.container(border=True):
        st.subheader("Live camera")
        columns = st.columns(4)
        columns[0].metric("Camera", STATUS_LABELS.get(current["state"], "Unknown"))
        columns[1].metric("Visible people", metrics.get("people", "—"))
        columns[2].metric("Scene motion", f"{metrics['motion']:.1f}%" if metrics else "—")
        columns[3].metric("Unread live alerts", unread if unread is not None else "—")
        jump("Open Live Camera", "Live Camera", "overview_live_camera")


@st.fragment(run_every=2)
def people():
    current = status()
    metrics = current.get("metrics")
    if not metrics:
        st.info(current["message"] if current["state"] != "live" else "Waiting for fresh detections.")
        if not current["ok"]:
            jump("Open Live Camera", "Live Camera", "people_open_live")
        return

    cols = st.columns(3)
    cols[0].metric("Visible now", metrics["people"])
    cols[1].metric("Session peak", current["peak_people"])
    cols[2].metric("Doorway estimate", metrics["estimate"] if metrics["estimate"] is not None else "—")

    if metrics["estimate"] is not None:
        st.caption(f"Estimated entries {metrics['entries']} · Estimated exits {metrics['exits']}")

    trend = pd.DataFrame(current["trend"]).rename(
        columns={"seconds": "Session time (s)", "people": "Visible people"}
    )
    if not trend.empty:
        st.line_chart(trend, x="Session time (s)", y="Visible people", color="#58e2cc")

    if metrics["detections"]:
        detections = pd.DataFrame(metrics["detections"]).drop(columns="label").rename(
            columns={"id": "Track ID", "confidence": "Model confidence", "activity": "Estimated activity"}
        )
        st.dataframe(detections, hide_index=True, column_config={
            "Model confidence": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent")
        })
    else:
        st.info("No people detected in the latest analyzed frame.")

    st.caption("Counts cover the visible camera frame. Track IDs can change after occlusion or reconnection.")