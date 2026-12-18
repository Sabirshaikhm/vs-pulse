"""Page 7: Room Analytics — Interactive Plotly charts powered by Pandas backend telemetry."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.features import sessions
from frontend.api import analytics, data_manager
from frontend.ui import components, layout


def render() -> None:
    """Render the Room Analytics page with real backend Plotly charts and occupancy."""
    layout.render_page_header(
        title="Room Analytics",
        subtitle="Motion, luminance, processing history, and duration comparisons powered by Pandas telemetry.",
        status_label="Backend Telemetry Live",
        status_type="success",
    )

    videos_df = data_manager.list_videos()
    vid_options: dict[str, str | None] = {"All Videos (Aggregated)": None}
    if not videos_df.empty:
        for _, row in videos_df.iterrows():
            vid_options[f"{row['original_filename']} ({row['status']})"] = str(row["video_id"])

    selected_label = st.selectbox("Analytics Scope", list(vid_options.keys()), key="analytics_scope_select")
    selected_video_id = vid_options[selected_label]

    motion_df = analytics.get_motion_over_time(selected_video_id)
    brightness_df = analytics.get_brightness_analysis(selected_video_id)
    proc_stats_df = analytics.get_processing_statistics()
    proc_hist_df = analytics.get_processing_history(selected_video_id)
    dist_df = analytics.get_motion_event_distribution(selected_video_id)
    comp_df = analytics.get_video_duration_comparison()

    avg_m = round(float(motion_df["motion_percent"].mean()), 2) if not motion_df.empty else 0.0
    max_m = round(float(motion_df["motion_percent"].max()), 2) if not motion_df.empty else 0.0
    avg_b = round(float(brightness_df["avg_brightness"].mean()), 1) if not brightness_df.empty else 0.0
    runs_cnt = len(proc_hist_df)
    components.render_kpi_grid(
        [
            {"label": "Mean Motion", "value": f"{avg_m:.1f}%", "subtitle": "Selected scope", "icon": "activity"},
            {"label": "Peak Motion", "value": f"{max_m:.1f}%", "subtitle": "Maximum burst", "icon": "alert"},
            {"label": "Mean Brightness", "value": f"{avg_b:.0f}", "subtitle": "0-255 luminance", "icon": "frames"},
            {"label": "Processing Runs", "value": str(runs_cnt), "subtitle": "Recorded OpenCV jobs", "icon": "check"},
        ],
        columns=4,
    )

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        if motion_df.empty:
            components.render_empty_state(
                title="Motion Over Video Time",
                description="Process an uploaded video to plot frame-by-frame motion intensity.",
                badge="No Motion Data",
            )
        else:
            fig_motion = px.area(
                motion_df,
                x="timestamp_sec",
                y="motion_percent",
                color="video_id" if selected_video_id is None else None,
                labels={"timestamp_sec": "Time (s)", "motion_percent": "Motion (%)"},
                color_discrete_sequence=["#58e2cc", "#aba6ff", "#22C55E", "#F59E0B"],
            )
            components.apply_visionpulse_plotly_theme(fig_motion, title="Motion Over Video Time", height=290)
            st.plotly_chart(fig_motion, use_container_width=True)

    with c2:
        if brightness_df.empty:
            components.render_empty_state(
                title="Frame Brightness Analysis",
                description="Mean, minimum, and maximum luminance curves populate after OpenCV processing.",
                badge="No Luminance Data",
            )
        else:
            fig_bright = go.Figure()
            fig_bright.add_trace(
                go.Scatter(
                    x=brightness_df["timestamp_sec"],
                    y=brightness_df["max_brightness"],
                    mode="lines",
                    name="Max",
                    line=dict(color="rgba(242, 212, 119, 0.4)", width=1),
                )
            )
            fig_bright.add_trace(
                go.Scatter(
                    x=brightness_df["timestamp_sec"],
                    y=brightness_df["avg_brightness"],
                    mode="lines",
                    name="Mean",
                    line=dict(color="#58e2cc", width=2.3, shape="spline"),
                    fill="tonexty",
                    fillcolor="rgba(212, 175, 55, 0.12)",
                )
            )
            fig_bright.add_trace(
                go.Scatter(
                    x=brightness_df["timestamp_sec"],
                    y=brightness_df["min_brightness"],
                    mode="lines",
                    name="Min",
                    line=dict(color="#a4b5cd", width=1, dash="dot"),
                )
            )
            fig_bright.update_layout(xaxis_title="Time (s)", yaxis_title="Luminance (0-255)")
            components.apply_visionpulse_plotly_theme(fig_bright, title="Frame Brightness Analysis", height=290)
            st.plotly_chart(fig_bright, use_container_width=True)

    c3, c4 = st.columns(2, gap="medium")
    with c3:
        if dist_df.empty:
            components.render_empty_state(
                title="Motion Event Distribution",
                description="Severity distribution populates when motion bursts exceed threshold.",
                badge="No Events",
            )
        else:
            fig_dist = px.pie(
                dist_df,
                names="severity",
                values="event_count",
                hole=0.52,
                color="severity",
                color_discrete_map={"Low": "#22C55E", "Moderate": "#58e2cc", "High": "#F59E0B", "Critical": "#EF4444"},
            )
            components.apply_visionpulse_plotly_theme(fig_dist, title="Motion Event Distribution", height=290)
            st.plotly_chart(fig_dist, use_container_width=True)

    with c4:
        if proc_stats_df.empty:
            components.render_empty_state(
                title="Video Processing Statistics",
                description="Run counts and mean durations appear once processing jobs finish.",
                badge="No Runs",
            )
        else:
            fig_proc = px.bar(
                proc_stats_df,
                x="status",
                y="run_count",
                text="avg_duration_sec",
                color="status",
                color_discrete_map={"Completed": "#22C55E", "Failed": "#EF4444"},
                labels={"status": "Status", "run_count": "Runs"},
            )
            fig_proc.update_traces(texttemplate="Avg %{text}s", textposition="outside")
            components.apply_visionpulse_plotly_theme(fig_proc, title="Video Processing Statistics", height=290)
            st.plotly_chart(fig_proc, use_container_width=True)

    c5, c6 = st.columns(2, gap="medium")
    with c5:
        if comp_df.empty:
            components.render_empty_state(
                title="Video Duration Comparison",
                description="Upload videos to compare clip durations and average motion intensity.",
                badge="No Videos",
            )
        else:
            fig_dur = px.bar(
                comp_df,
                x="original_filename",
                y="duration_sec",
                color="avg_motion_percent",
                color_continuous_scale=["#263549", "#58e2cc", "#aba6ff"],
                labels={"original_filename": "Clip", "duration_sec": "Duration (s)", "avg_motion_percent": "Avg Motion %"},
            )
            components.apply_visionpulse_plotly_theme(fig_dur, title="Video Duration Comparison", height=290)
            st.plotly_chart(fig_dur, use_container_width=True)

    with c6:
        if proc_hist_df.empty:
            components.render_empty_state(
                title="Processing History",
                description="Execution timings and sampled frame counts appear after processing.",
                badge="No History",
            )
        else:
            fig_hist = px.scatter(
                proc_hist_df,
                x="frames_sampled",
                y="processing_duration_sec",
                size="frames_total",
                color="status",
                hover_data=["filename", "output_codec", "avg_motion_percent"],
                color_discrete_map={"Completed": "#58e2cc", "Failed": "#EF4444"},
                labels={"frames_sampled": "Sampled Frames", "processing_duration_sec": "Duration (s)"},
            )
            components.apply_visionpulse_plotly_theme(fig_hist, title="Processing History Performance", height=290)
            st.plotly_chart(fig_hist, use_container_width=True)

    if not proc_hist_df.empty:
        with st.expander("Processing History Table"):
            st.dataframe(
                proc_hist_df[
                    [
                        "run_id",
                        "filename",
                        "status",
                        "processing_duration_sec",
                        "frames_total",
                        "frames_sampled",
                        "sample_rate",
                        "output_codec",
                        "avg_motion_percent",
                        "motion_events_detected",
                        "started_at",
                    ]
                ],
                use_container_width=True,
                hide_index=True,
            )

    st.markdown('<div style="height: 12px;"></div>', unsafe_allow_html=True)
    st.subheader("Occupancy over time")
    if selected_video_id:
        summary = data_manager.load_processing_summary_json(selected_video_id) or {}
        if summary.get("vision"):
            sessions.analytics(summary)
        else:
            st.info("Run AI analysis in People Detection for this clip.")
    else:
        st.caption("Select one video above to view its occupancy timeline.")
