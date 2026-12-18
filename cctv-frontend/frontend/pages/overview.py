"""VisionPulse workspace overview."""

from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.api import analytics, data_manager, local_url, notification_manager
from frontend.features import analysis, live
from frontend.features.uploads import video_uploader
from frontend.ui import components, navigation

CHAMPAGNE = "#edc3a1"
COPPER = "#be896d"
CREAM = "#fff0dc"

OVERVIEW_CSS = """
<style>
.st-key-vp_overview {
    gap: 18px;
}

.st-key-vp_overview .vp-section-title {
    margin: 0;
}

.st-key-vp_overview .st-key-vp_cctv_workspace {
    background:
        radial-gradient(ellipse at 0 0, #764c3038, transparent 55%),
        linear-gradient(145deg, #211b18, #151414 70%) !important;
}

.st-key-vp_overview .st-key-vp_cctv_workspace video {
    display: block;
    width: 100%;
    aspect-ratio: 16 / 9;
    object-fit: contain;
    background: #0a0909;
    border: 1px solid var(--vp-border, #39312d);
    border-radius: 14px;
}

.st-key-vp_overview .st-key-vp_overview_clip_details,
.st-key-vp_overview .st-key-vp_overview_chart {
    background: var(--vp-card, #191717);
    border-color: var(--vp-border, #39312d);
    border-radius: 18px;
}

.st-key-vp_overview .vp-clip-meta {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 1px 14px;
    margin: 0;
}

.st-key-vp_overview .vp-clip-meta div {
    min-width: 0;
    padding: 10px 0;
    border-bottom: 1px solid var(--vp-border, #39312d);
}

.st-key-vp_overview .vp-clip-meta dt {
    color: var(--vp-muted, #a3978d);
    font-size: 12px;
}

.st-key-vp_overview .vp-clip-meta dd {
    margin: 4px 0 0;
    font-size: 14px;
    color: var(--vp-text, #f7f4ef);
    overflow-wrap: anywhere;
}

.st-key-vp_overview .vp-kpi-grid-6 {
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 143px), 1fr));
}

@media (max-width: 900px) {
    .st-key-vp_overview_header > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"],
    .st-key-vp_overview_featured > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"],
    .st-key-vp_overview_updates > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"],
    .st-key-vp_overview_charts > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap;
    }

    .st-key-vp_overview_header > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    .st-key-vp_overview_featured > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    .st-key-vp_overview_updates > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    .st-key-vp_overview_charts > [data-testid="stVerticalBlock"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        flex: 0 0 100% !important;
        width: 100% !important;
        min-width: 0 !important;
    }
}
</style>
"""


def render_header() -> None:
    with st.container(key="vp_overview_header"):
        title, actions = st.columns([2.4, 1.2], vertical_alignment="center")

        with title:
            st.markdown(
                '<h1 class="vp-main-title">Workspace overview</h1>'
                '<p class="vp-page-subtitle">Review CCTV footage, recent activity, '
                'and analysis in one place.</p>',
                unsafe_allow_html=True,
            )

        with actions:
            upload, refresh = st.columns([1.3, 1], gap="small")

            with upload:
                with st.popover(
                    "Upload video",
                    icon=":material/upload:",
                    type="primary",
                    use_container_width=True,
                ):
                    result = video_uploader("ov_header_uploader", "ov_hdr")
                    if result and not result["ok"]:
                        st.error(result["message"])

            with refresh:
                if st.button(
                    "Refresh",
                    icon=":material/refresh:",
                    key="ov_refresh_btn",
                    use_container_width=True,
                ):
                    st.rerun()


def render_featured_clip(videos_df):
    with st.container(border=True, key="vp_cctv_workspace"):
        title, action = st.columns([1.5, 1], vertical_alignment="center")
        with title:
            st.markdown("### Featured camera")
            st.caption("Recorded CCTV footage")

        with action:
            if st.button(
                "Open Monitoring",
                icon=":material/videocam:",
                key="ov_open_monitoring",
                use_container_width=True,
            ):
                st.session_state["cctv_source"] = "Recorded footage"
                navigation.set_page("CCTV Monitoring")
                st.rerun()

        if videos_df.empty:
            components.render_cctv_empty_viewport(
                title="No footage available",
                subtitle="Upload an MP4, AVI, MOV, or MKV clip to review it here.",
            )
            result = video_uploader("ov_empty_uploader", "ov_empty")
            if result and not result["ok"]:
                st.error(result["message"])
            return None, {}

        video_labels = {
            str(row["video_id"]): f"{row['original_filename']} ({row['status']})"
            for _, row in videos_df.iterrows()
        }
        video_ids = list(video_labels)
        previous_id = str(st.session_state.get("selected_video_id", ""))
        default_index = video_ids.index(previous_id) if previous_id in video_labels else 0

        selector, process = st.columns([2.2, 1], vertical_alignment="center")

        with selector:
            selected_id = st.selectbox(
                "Choose CCTV clip",
                video_ids,
                index=default_index,
                format_func=video_labels.__getitem__,
                label_visibility="collapsed",
                key="ov_preview_select",
            )

        st.session_state["selected_video_id"] = selected_id
        video = data_manager.get_video(selected_id) or {}

        with process:
            if st.button(
                "Motion only",
                icon=":material/play_circle:",
                type="primary",
                key="ov_quick_process",
                use_container_width=True,
            ):
                analysis.start(selected_id, False)

        original, processed = st.tabs(["Original video", "Processed video"])

        with original:
            original_url = local_url(selected_id, "original")
            if original_url:
                st.video(original_url)
            else:
                components.render_cctv_empty_viewport(
                    "Original file missing",
                    "Re-upload the footage in CCTV Monitoring.",
                )

        with processed:
            processed_url = local_url(selected_id, "processed")
            if processed_url:
                suffix = Path(str(video.get("processed_path") or "")).suffix.lower()
                video_format = "video/webm" if suffix == ".webm" else "video/mp4"
                st.video(processed_url, format=video_format)
            else:
                components.render_cctv_empty_viewport(
                    "Processed footage unavailable",
                    "Choose Motion only to run OpenCV motion detection.",
                )

        return selected_id, video


def render_clip_details(video) -> None:
    with st.container(border=True, key="vp_overview_clip_details"):
        st.markdown("### Clip details")

        if not video:
            st.caption("Clip details appear when footage is available.")
            return

        st.write(str(video.get("original_filename") or "Untitled clip"))
        duration = video.get("duration_sec")
        details = [
            ("Status", video.get("status") or "Uploaded"),
            ("Resolution", video.get("resolution") or "—"),
            ("Frame rate", video.get("fps", "—")),
            ("Duration", f"{duration}s" if duration is not None else "—"),
        ]

        items = "".join(
            f"<div><dt>{components.esc(label)}</dt>"
            f"<dd>{components.esc(value)}</dd></div>"
            for label, value in details
        )
        st.markdown(f'<dl class="vp-clip-meta">{items}</dl>', unsafe_allow_html=True)


def render_performance(last_run) -> None:
    with st.container(border=True, key="vp_pipeline_card"):
        st.markdown("### Analysis performance")
        video_id = last_run.get("video_id") if last_run else None
        summary = data_manager.load_processing_summary_json(video_id) if video_id else None

        if not summary:
            st.caption("Run analysis to see processing speed and AI sample results.")
            return

        st.caption(f"Last completed clip · {summary.get('filename', 'Unnamed clip')}")
        st.write(
            f"{summary.get('processing_fps', '—')} FPS · "
            f"{summary.get('ai_status', 'Motion only')}"
        )

        vision = summary.get("vision") or {}
        timeline = vision.get("timeline") or []
        if not timeline:
            return

        latest = timeline[-1]
        st.caption(
            f"{vision.get('device', '—')} · "
            f"{vision.get('inference_ms', '—')} ms per AI sample"
        )
        st.write(
            f"Visible {latest.get('people', '—')} · "
            f"Objects {latest.get('objects', '—')} · Active {latest.get('active', '—')}"
        )

        if "events" in vision:
            st.write(f"Possible events {len(vision.get('events') or [])}")

        if vision.get("estimated") is not None:
            st.write(
                f"Estimated {vision['estimated']} · "
                f"In {vision.get('entries', '—')} · Out {vision.get('exits', '—')}"
            )
        else:
            st.caption("Room estimates and crossing counts require a configured doorway.")


def render_metrics(kpis, notifications, unread) -> None:
    components.render_kpi_grid(
        [
            {
                "label": "Total videos",
                "value": str(kpis["total_videos"]),
                "subtitle": "Local video archive",
                "icon": "video",
                "highlight_gold": True,
            },
            {
                "label": "Processed videos",
                "value": str(kpis["processed_videos"]),
                "subtitle": f"{kpis['total_motion_events']} motion events",
                "icon": "check",
            },
            {
                "label": "Frames analyzed",
                "value": f"{kpis['total_frames_analyzed']:,}",
                "subtitle": f"Luminance {kpis['avg_brightness']:.0f}/255",
                "icon": "frames",
            },
            {
                "label": "Motion intensity",
                "value": f"{kpis['avg_motion_percent']:.1f}%",
                "subtitle": f"Peak {kpis['max_motion_percent']:.1f}%",
                "icon": "activity",
            },
            {
                "label": "Visible people",
                "value": str(kpis.get("last_occupancy", "—")),
                "subtitle": "Last AI sample" if "last_occupancy" in kpis else "Run AI analysis",
                "icon": "people",
                "pending_ai": "last_occupancy" not in kpis,
            },
            {
                "label": "Alerts",
                "value": str(len(notifications)),
                "subtitle": f"{unread} unread",
                "icon": "alert",
            },
        ],
        columns=6,
    )


def show_chart(figure, title, empty_description) -> None:
    if figure is None:
        components.render_empty_state(title, empty_description, "Awaiting data")
        return

    with st.container(border=True, key="vp_overview_chart_" + title.lower().replace(" ", "_")):
        components.apply_visionpulse_plotly_theme(figure, title=title, height=290)
        figure.update_layout(
            paper_bgcolor="#191717",
            plot_bgcolor="#191717",
            font_color="#f7f4ef",
        )
        figure.update_xaxes(gridcolor="#39312d", zerolinecolor="#39312d")
        figure.update_yaxes(gridcolor="#39312d", zerolinecolor="#39312d")
        st.plotly_chart(figure, use_container_width=True)


def render_insights(selected_id) -> None:
    motion = analytics.get_motion_over_time(selected_id)
    brightness = analytics.get_brightness_analysis(selected_id)
    history = analytics.get_processing_history()
    events = analytics.get_motion_event_distribution(selected_id)

    with st.container(key="vp_overview_charts"):
        st.markdown("### Activity insights")
        left, right = st.columns(2, gap="medium")

        with left:
            figure = None
            if not motion.empty:
                figure = go.Figure(
                    go.Scatter(
                        x=motion["timestamp_sec"],
                        y=motion["motion_percent"],
                        mode="lines",
                        line=dict(color=CHAMPAGNE, width=2.2),
                        fill="tozeroy",
                        fillcolor="rgba(237,195,161,0.14)",
                    )
                )
                figure.update_layout(xaxis_title="Time (s)", yaxis_title="Motion (%)")

            show_chart(
                figure,
                "Motion intensity over time",
                "Process a CCTV clip to see motion levels over time.",
            )

        with right:
            figure = None
            if not brightness.empty:
                figure = go.Figure(
                    go.Scatter(
                        x=brightness["timestamp_sec"],
                        y=brightness["avg_brightness"],
                        mode="lines",
                        line=dict(color=COPPER, width=2.2),
                    )
                )
                figure.update_layout(xaxis_title="Time (s)", yaxis_title="Luminance (0–255)")

            show_chart(
                figure,
                "Frame brightness",
                "Frame brightness appears once OpenCV analysis finishes.",
            )

        left, right = st.columns(2, gap="medium")

        with left:
            figure = None
            if not history.empty:
                figure = px.bar(
                    history.head(10),
                    x="filename",
                    y="processing_duration_sec",
                    color="status",
                    color_discrete_map={"Completed": CHAMPAGNE, "Failed": "#ef7070"},
                    labels={"filename": "Clip", "processing_duration_sec": "Duration (s)"},
                )

            show_chart(
                figure,
                "Processing history",
                "Processing times appear after analysis runs.",
            )

        with right:
            figure = None
            if not events.empty:
                figure = px.pie(
                    events,
                    names="severity",
                    values="event_count",
                    hole=0.52,
                    color="severity",
                    color_discrete_map={
                        "Low": CREAM,
                        "Moderate": CHAMPAGNE,
                        "High": COPPER,
                        "Critical": "#ef7070",
                    },
                )

            show_chart(
                figure,
                "Motion event distribution",
                "Detected motion bursts are grouped here by severity.",
            )

    if not history.empty:
        st.markdown("### Recent processing history")
        columns = [
            "filename",
            "status",
            "processing_duration_sec",
            "frames_total",
            "frames_sampled",
            "output_codec",
            "avg_motion_percent",
            "motion_events_detected",
            "started_at",
        ]
        available = [name for name in columns if name in history.columns]
        st.dataframe(history[available].head(6), use_container_width=True, hide_index=True)

def render() -> None:
    """Show the camera first, with analysis and history available below."""
    with st.container(key="vp_overview"):
        st.markdown(OVERVIEW_CSS, unsafe_allow_html=True)
        render_header()
        live.overview()

        videos = data_manager.list_videos()
        kpis = analytics.get_overview_kpis()
        notifications = notification_manager.get_notifications()
        unread = sum(1 for item in notifications if not item.get("read", False))
        last_run = kpis.get("last_run")

        with st.container(key="vp_overview_featured"):
            camera, details = st.columns([2.35, 1], gap="medium")

            with camera:
                selected_id, video = render_featured_clip(videos)

            with details:
                render_clip_details(video)

        with st.expander("Workspace statistics", icon=":material/analytics:"):
            render_metrics(kpis, notifications, unread)

        with st.expander("Processing and activity", icon=":material/timeline:"):
            with st.container(key="vp_overview_updates"):
                processing, activity = st.columns([1, 1], gap="medium")

                with processing:
                    components.render_processing_summary_card(last_run)
                    render_performance(last_run)

                with activity:
                    components.render_recent_activity_card(
                        analytics.get_activity_timeline().head(4)
                    )
                    components.render_notifications_panel_card(
                        notifications[:2], unread
                    )

        with st.expander("Charts and processing history", icon=":material/show_chart:"):
            render_insights(selected_id)