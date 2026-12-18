"""Check Streamlit reruns and replacement files with identical names."""
from types import SimpleNamespace
from unittest.mock import Mock

from frontend.features import uploads


def test_upload_once_per_file(monkeypatch):
    state = {}
    monkeypatch.setattr(uploads, "st", SimpleNamespace(session_state=state))
    submit = Mock(return_value={"ok": False, "message": "Invalid clip"})
    monkeypatch.setattr(uploads, "upload", submit)
    clip = SimpleNamespace(file_id="first", name="camera.mp4", getvalue=lambda: b"clip")
    result = uploads.handle_upload(clip, "monitoring")
    assert uploads.handle_upload(clip, "monitoring") == result
    submit.assert_called_once_with("camera.mp4", b"clip")

    clip.file_id = "second"
    uploads.handle_upload(clip, "monitoring")
    assert submit.call_count == 2
    assert uploads.handle_upload(None, "monitoring") is None
    assert not state
