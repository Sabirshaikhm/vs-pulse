"""Page 6: Activity Timeline — Vertical event timeline with search, filters, timestamps, and CSV export."""

from __future__ import annotations

import streamlit as st

from frontend.api import analytics, config_manager, data_manager, notification_manager
from frontend.ui import components, layout

EVENT_TYPES = [
    "All",
    "Video Uploaded",
    "Processing Started",
    "Processing Completed",
    "Motion Event Detected",
    "Processing Error",
    "File Deleted",
    "Export Completed",
]


def render() -> None:
    """Render the chronological Activity Timeline page."""
    layout.render_page_header(
        title="Activity Timeline",
        subtitle="Chronological ledger of uploads, OpenCV jobs, motion bursts, errors, and deletions.",
        status_label="CSV Ledger Active",
        status_type="success",
    )

    f1, f2, f3, f4 = st.columns([1.5, 1, 1, 0.9], vertical_alignment="bottom")
    with f1:
        search_q = st.text_input("Search Events", placeholder="Filter by filename, event, or message...", key="timeline_search")
    with f2:
        event_filter = st.selectbox("Event Type", EVENT_TYPES, key="timeline_event_filter")
    with f3:
        videos_df = data_manager.list_videos()
        vid_options = {"All": "All"}
        if not videos_df.empty:
            for _, row in videos_df.iterrows():
                vid_options[str(row["original_filename"])] = str(row["video_id"])
        vid_label = st.selectbox("Video Clip", list(vid_options.keys()), key="timeline_video_filter")
        vid_id_filter = vid_options[vid_label]

    timeline_df = analytics.get_activity_timeline(
        event_type=event_filter,
        video_id=vid_id_filter,
        search_query=search_q,
    )

    with f4:
        if not timeline_df.empty:
            csv_bytes = timeline_df.to_csv(index=False).encode("utf-8")
            if st.download_button(
                "Export CSV",
                data=csv_bytes,
                file_name=f"visionpulse_timeline_{config_manager.utc_now_iso()[:10]}.csv",
                mime="text/csv",
                icon=":material/download:",
                use_container_width=True,
                key="dl_timeline_csv",
            ):
                notification_manager.add_notification(
                    category="Export Completed",
                    title="Timeline CSV Exported",
                    message=f"Exported {len(timeline_df)} activity log entries.",
                    level="success",
                )
        else:
            st.button("Export CSV", icon=":material/download:", disabled=True, use_container_width=True)

    st.caption(f"Displaying `{len(timeline_df)}` event(s) from `data/activity_logs.csv`.")

    if timeline_df.empty:
        components.render_empty_state(
            title="No Matching Timeline Events",
            description="Upload or process a CCTV clip, or clear your active search filters.",
            badge="Empty Timeline",
        )
        return

    timeline_rows_html: list[str] = []
    for _, row in timeline_df.iterrows():
        ev_type = str(row.get("event_type", "System"))
        badge_cls = "vp-pill-gold"
        if ev_type in ("Processing Completed", "Video Uploaded", "Export Completed"):
            badge_cls = "vp-pill-success"
        elif ev_type == "Motion Event Detected":
            badge_cls = "vp-pill-warning"
        elif ev_type in ("Processing Error", "File Deleted"):
            badge_cls = "vp-pill-error"

        details_str = str(row.get("details", "") or "").strip()
        details_html = (
            f'<div class="vp-mono" style="font-size:11.5px;color:#8b9cb6;margin-top:4px;">{components.esc(details_str)}</div>'
            if details_str and details_str != "nan"
            else ""
        )
        timeline_rows_html.append(
            f'<div class="vp-vtimeline-item" style="padding-bottom:14px;">'
            f'<span class="vp-vtimeline-dot"></span>'
            f'<div class="vp-card vp-notif-animate" style="margin-bottom:0;">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">'
            f'<div style="display:flex;align-items:center;gap:8px;">'
            f'<span class="vp-pill {badge_cls}" style="padding:2px 8px;font-size:11px;">{components.esc(ev_type)}</span>'
            f'<span class="vp-mono" style="font-size:12px;color:#aba6ff;">{components.esc(row.get("filename", "") or "System")}</span>'
            f'</div>'
            f'<span class="vp-mono" style="font-size:11.5px;color:#a4b5cd;">{components.esc(row.get("timestamp", ""))}</span>'
            f'</div>'
            f'<div style="margin-top:6px;font-size:13.5px;color:#F5F5F5;">{components.esc(row.get("message", ""))}</div>'
            f'{details_html}'
            f'</div>'
            f'</div>'
        )

    st.markdown(f'<div class="vp-vtimeline">{"".join(timeline_rows_html)}</div>', unsafe_allow_html=True)
