"""Upload handling shared by the dashboard and monitoring page."""
import streamlit as st

from frontend.api import upload


def handle_upload(file, source: str) -> dict | None:
    """Submit each Streamlit upload once and retain its status across reruns."""
    key = f"upload_result_{source}"
    if file is None:
        st.session_state.pop(key, None)
        return None

    previous_id, result = st.session_state.get(key, (None, None))
    if previous_id != file.file_id:
        result = upload(file.name, file.getvalue())
        st.session_state[key] = (file.file_id, result)
        if result["ok"]:
            st.session_state["selected_video_id"] = result["video"]["video_id"]
            st.toast(result["message"])
            st.rerun()
    return result


def video_uploader(key: str, source: str) -> dict | None:
    """Use the same file types and per-file limit at every entry point."""
    file = st.file_uploader(
        "Drag and drop CCTV footage or browse files",
        type=["mp4", "avi", "mov", "mkv"],
        max_upload_size=500,
        key=key,
    )
    return handle_upload(file, source)
