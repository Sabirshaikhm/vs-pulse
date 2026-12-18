"""Reports from live camera sessions and recorded clips."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from frontend.api import call, data_manager, local_url, report_generator
from frontend.features import live
from frontend.ui import components, layout


def render() -> None:
    """Render the Rule-Based Reports page with computer vision results."""
    layout.render_page_header(
        title="AI Reports",
        subtitle="Review motion, people counts, and events from live sessions or recorded clips.",
        status_label="Local reports",
        status_type="gold",
    )

    source = st.radio("Report source", ["Live sessions", "Recorded clips"], horizontal=True, key="report_source")
    if source == "Live sessions":
        render_live_reports()
    else:
        render_recorded_reports()


def render_live_reports():
    st.caption("The summary is generated from saved YOLO and motion measurements.")
    sessions = call("live_camera.history")
    if not sessions:
        st.info("Start a camera session to generate a live report.")
        live.jump("Open Live Camera", "Live Camera", "report_open_live")
        return
    options = {session["id"]: session for session in sessions}
    session_id = st.selectbox(
        "Camera session", options, key="live_report_session",
        format_func=lambda key: (
            f"{options[key]['source']} · {options[key]['started_at']} · {options[key]['state'].title()}"
        ),
    )
    show_live_report(session_id)


@st.fragment(run_every=3)
def show_live_report(session_id):
    report = call("live_camera.report", session_id)
    if report is None:
        st.info("This camera session is no longer available.")
        return
    session, totals = report["session"], report["totals"]
    st.caption(f"{session['state'].title()} · {session['detector']} · {session['device'] or 'Device pending'}")
    cols = st.columns(4)
    cols[0].metric("Analyzed frames", totals["samples"])
    cols[1].metric("Peak visible people", totals["peak_people"] if totals["samples"] else "—")
    cols[2].metric("Peak motion", f"{totals['peak_motion']:g}%" if totals["samples"] else "—")
    cols[3].metric("Logged events", sum(report["alert_counts"].values()))
    for observation in report["summary"]:
        st.write(observation)
    if totals["entries"] is not None:
        st.caption(f"Estimated entries {totals['entries']} · Estimated exits {totals['exits']}")
    timeline = pd.DataFrame(report["timeline"])
    if not timeline.empty:
        timeline = timeline.rename(columns={"seconds": "Session time (s)", "people": "Visible people",
                                            "objects": "Other objects", "motion": "Peak motion (%)"})
        st.line_chart(timeline, x="Session time (s)", y="Visible people", color="#58e2cc")
        st.caption(f"The chart shows the peak over each {report['timeline_step_seconds']}-second interval with data.")
    if report["alerts"]:
        st.subheader("Recent events")
        st.dataframe(
            pd.DataFrame(report["alerts"])[["timestamp", "category", "message", "acknowledged_at"]],
            hide_index=True,
        )
    if session["ended_at"]:
        try:
            url = local_url("live_" + session_id, "annotated", download=True)
        except live.API_ERRORS:
            url = None
        if url:
            st.link_button("Download annotated MP4", url)

    file_prefix = f"live-report-{session_id[:10]}"
    json_col, csv_col = st.columns(2)
    json_col.download_button(
        "Download report JSON", json.dumps(report, indent=2), f"{file_prefix}.json",
        "application/json", on_click="ignore",
    )
    if not timeline.empty:
        csv_col.download_button(
            "Download timeline CSV", timeline.to_csv(index=False), f"{file_prefix}.csv",
            "text/csv", on_click="ignore",
        )


def render_recorded_reports() -> None:
    st.caption("Run AI analysis on a clip to include visible people, objects, and estimated activity.")

    videos_df = data_manager.list_videos()
    scope_map: dict[str, str | None] = {"All Uploaded Videos": None}
    if not videos_df.empty:
        for _, row in videos_df.iterrows():
            scope_map[f"{row['original_filename']} ({row['status']})"] = str(row["video_id"])

    c1, c2 = st.columns([2.2, 1], vertical_alignment="bottom")
    with c1:
        scope_label = st.selectbox("Report Scope", list(scope_map.keys()), key="report_scope_select")
    with c2:
        generate_clicked = st.button(
            "Generate Report",
            icon=":material/summarize:",
            type="primary",
            use_container_width=True,
        )

    target_vid_id = scope_map[scope_label]
    if (
        generate_clicked
        or "latest_rule_report" not in st.session_state
        or st.session_state.get("latest_rule_report_scope") != scope_label
    ):
        st.session_state.pop("export_json_ready", None)
        st.session_state.pop("export_csv_ready", None)
        st.session_state["latest_rule_report"] = report_generator.build_rule_based_report(target_vid_id)
        st.session_state["latest_rule_report_scope"] = scope_label

    report = st.session_state["latest_rule_report"]
    motion = report["motion_analysis"]
    proc = report["processing_statistics"]
    ev = report["event_summary"]

    if report.get("vision_results"):
        st.subheader("Computer vision results")
        for clip_id, result in report["vision_results"].items():
            st.write(f"{clip_id} · Peak occupancy {result['peak']} · Last count {result['latest']}")
            st.caption("Tracked classes: " + (", ".join(result["classes"]) or "None"))

    components.render_kpi_grid(
        [
            {"label": "Report Mode", "value": "Rule-Based", "subtitle": "Not AI-generated", "icon": "shield", "highlight_gold": True},
            {"label": "Frames Analyzed", "value": f"{motion['frames_analyzed']:,}", "subtitle": f"Mean motion {motion['avg_motion_percent']}%", "icon": "frames"},
            {"label": "Processing Time", "value": f"{proc['total_processing_duration_sec']}s", "subtitle": f"Completed runs: {proc['completed_runs']}", "icon": "clock"},
            {"label": "Motion Events", "value": str(ev["total_motion_events"]), "subtitle": f"Peak at {motion['peak_timestamp']}", "icon": "alert"},
        ],
        columns=4,
    )

    obs_col, exp_col = st.columns([1.45, 1], gap="medium")
    with obs_col:
        st.markdown('<div class="vp-section-title">Report Preview & Observations</div>', unsafe_allow_html=True)
        obs_items = "".join(
            f'<div style="padding:8px 0;border-bottom:1px solid #1f2d40;font-size:13.5px;color:#F5F5F5;">'
            f'<span style="color:#58e2cc;font-weight:700;margin-right:8px;">•</span>{components.esc(obs)}</div>'
            for obs in report.get("rule_based_observations", [])
        )
        st.markdown(f'<div class="vp-card">{obs_items}</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame([motion]), use_container_width=True, hide_index=True)

    with exp_col:
        st.markdown('<div class="vp-section-title">Export & Downloads</div>', unsafe_allow_html=True)
        with st.container(border=True, key="vp_upload_card"):
            st.markdown(
                '<div style="font-size:13px;font-weight:600;color:#F5F5F5;margin-bottom:4px;">Local Export Target</div>'
                '<div style="font-size:12px;color:#a4b5cd;margin-bottom:10px;">Saved to <code>data/exports/</code> and available for immediate download.</div>',
                unsafe_allow_html=True,
            )

            if st.button("Save JSON Report", icon=":material/data_object:", use_container_width=True, key="btn_prep_json"):
                path_j, text_j = report_generator.export_report_json(report)
                st.session_state["export_json_ready"] = (path_j, text_j)
                st.success(f"Saved `data/exports/{path_j}`")

            if "export_json_ready" in st.session_state:
                fname_j, content_j = st.session_state["export_json_ready"]
                st.download_button(
                    "Download JSON",
                    data=content_j.encode("utf-8"),
                    file_name=fname_j,
                    mime="application/json",
                    icon=":material/download:",
                    use_container_width=True,
                    key="dl_report_json",
                )

            if st.button("Save CSV Report", icon=":material/table_view:", use_container_width=True, key="btn_prep_csv"):
                path_c, text_c = report_generator.export_report_csv(report)
                st.session_state["export_csv_ready"] = (path_c, text_c)
                st.success(f"Saved `data/exports/{path_c}`")

            if "export_csv_ready" in st.session_state:
                fname_c, content_c = st.session_state["export_csv_ready"]
                st.download_button(
                    "Download CSV",
                    data=content_c.encode("utf-8"),
                    file_name=fname_c,
                    mime="text/csv",
                    icon=":material/download:",
                    use_container_width=True,
                    key="dl_report_csv",
                )

    st.markdown('<div class="vp-section-title" style="margin-top:12px;">Video Information Summary</div>', unsafe_allow_html=True)
    if report["video_information"]:
        vid_table = pd.DataFrame(report["video_information"])
        cols_to_show = [
            c
            for c in ["video_id", "original_filename", "resolution", "fps", "frame_count", "duration_sec", "status", "avg_motion_percent", "max_motion_percent"]
            if c in vid_table.columns
        ]
        st.dataframe(vid_table[cols_to_show], use_container_width=True, hide_index=True)
    else:
        st.info("No videos registered yet.")
