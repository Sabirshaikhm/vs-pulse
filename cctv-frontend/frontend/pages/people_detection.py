"""Visible people and tracks from a live camera or an analyzed clip."""

import streamlit as st

from frontend.features import live
from frontend.features.vision import render_vision
from frontend.ui import layout


def render():
    layout.render_page_header(
        "People Detection", "View detected people, track IDs, and changes in occupancy.",
        status_label="YOLO + ByteTrack", status_type="gold",
    )
    source = st.radio("Source", ["Live camera", "Recorded clips"], horizontal=True, key="people_source")
    if source == "Live camera":
        live.people()
    else:
        render_vision("People Detection", "", "people", show_header=False)
