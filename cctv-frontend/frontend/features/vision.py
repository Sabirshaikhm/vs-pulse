"""Shared clip selection, inference and charts for the three vision pages."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.ui import layout, navigation
from frontend.api import data_manager, local_url
from frontend.features import analysis


def occupancy_chart(ai):
    fig = px.line(ai["timeline"], x="seconds", y="people", line_shape="hv",
                  labels={"seconds": "Clip time (s)", "people": "Visible people"},
                  color_discrete_sequence=["#58e2cc"], markers=len(ai["timeline"]) < 3)
    fig.update_yaxes(rangemode="tozero", dtick=1 if ai["peak"] < 10 else None)
    fig.update_layout(height=280, margin=dict(t=12, b=15))
    st.plotly_chart(fig, use_container_width=True)


def render_vision(title, subtitle, mode, *, show_header=True):
    if show_header:
        layout.render_page_header(title=title, subtitle=subtitle,
                                  status_label="YOLO + ByteTrack", status_type="gold")
    videos = data_manager.list_videos()
    if videos.empty:
        st.info("Upload footage in CCTV Monitoring to start analysis.")
        if st.button("Open CCTV Monitoring", key=f"open_{mode}"):
            navigation.set_page("CCTV Monitoring")
            st.rerun()
        return

    options = dict(zip(videos.video_id, videos.original_filename))
    ids = list(options)
    active = st.session_state.get("selected_video_id")
    video_id = st.selectbox("Video", ids, index=ids.index(active) if active in ids else 0,
                            format_func=lambda k: f"{options[k]} · {k}", key=f"clip_{mode}")
    st.session_state["selected_video_id"] = video_id
    summary = data_manager.load_processing_summary_json(video_id) or {}
    ai = summary.get("vision")
    st.caption("Analysis updates the processed clip and results for all three vision pages. CPU processing may take time.")
    if st.button("Run AI analysis", type="primary", key=f"analyze_{mode}"):
        analysis.start(video_id,True)

    if not ai:
        st.info("Run AI analysis to see results for this clip.")
        return

    people = [t for t in ai["tracks"] if t["label"] == "person"]
    objects = [t for t in ai["tracks"] if t["label"] != "person"]
    cols = st.columns(4)
    for col, (label, value) in zip(cols, [
        ("Last visible", ai["latest"]), ("Peak visible", ai["peak"]),
        ("Person tracks", len(people)), ("Object tracks", len(objects)),
    ]):
        col.metric(label, value)
    st.caption("Counts refer to sampled frames. Track IDs are temporary and can change after occlusion.")
    tracks = objects if mode == "objects" else people
    if "average" in ai:
        st.caption(f"{ai['detector']} · {ai['device']} · {ai['inference_ms']} ms/sample · "
                   f"Visible average {ai['average']} · {len(ai['tracks'])} distinct track IDs")
        if ai["estimated"] is not None:
            st.write(f"Estimated occupancy {ai['estimated']} · Entries {ai['entries']} · Exits {ai['exits']}")
        else:
            st.caption("Configure a two-way line in Settings to estimate room occupancy.")
    if mode == "people":
        occupancy_chart(ai)
    elif mode == "activities":
        st.caption("Estimated from joint positions and image movement. Camera motion and occlusion can affect results.")
        if ai.get("activity_history"):
            st.caption("Heuristic score is the fraction of recent votes supporting this label.")
            st.dataframe(ai["activity_history"],hide_index=True)
            active = pd.Series([t.get("activity","Unknown") for t in people if t.get("status")=="Active"],dtype=str)
            labels = ["Standing","Sitting","Walking","Running","Bending","Inactive","Unknown","Hand raised"]
            st.dataframe(active.value_counts().reindex(labels,fill_value=0).rename("Last sample"),use_container_width=True)
        if ai["activities"]:
            chart = pd.DataFrame(ai["activities"].items(), columns=["Activity", "Person samples"])
            st.plotly_chart(px.bar(chart, x="Activity", y="Person samples",
                                   color_discrete_sequence=["#58e2cc"]), use_container_width=True)
    elif objects or ai.get("objects"):
        counts = pd.Series(ai["objects"]) if ai.get("objects") else pd.Series([t["label"] for t in objects]).value_counts()
        st.bar_chart(counts, color="#58e2cc")

    if tracks:
        table = pd.DataFrame(tracks).drop(columns="path").rename(columns={
            "start": "First seen (s)", "end": "Last seen (s)", "distance_px": "Travel (px)",
            "activity": "Last estimate", "id": "Track", "label": "Class",
        })
        st.dataframe(table, hide_index=True, use_container_width=True)
        st.download_button("Export tracks", table.to_csv(index=False), f"{video_id}_{mode}.csv", "text/csv")
        paths = {t["id"]: t["path"] for t in tracks}
        selected = st.selectbox("Movement path · track ID", list(paths), key=f"path_{mode}_{video_id}")
        path = pd.DataFrame(paths[selected], columns=["Seconds", "X", "Y"])
        fig = px.line(path, x="X", y="Y", markers=True, hover_data=["Seconds"],
                      color_discrete_sequence=["#58e2cc"])
        fig.update_yaxes(autorange="reversed", scaleanchor="x")
        fig.update_layout(height=300, title="Position in video pixels")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No matching tracks in this clip.")

    if st.toggle("Show annotated video", key=f"preview_{mode}"):
        clip = local_url(video_id, "processed")
        if clip:
            mime = "video/webm" if Path(summary["processed_path"]).suffix == ".webm" else "video/mp4"
            st.video(clip, format=mime)
        else:
            st.warning("Processed video unavailable. Run analysis again.")
