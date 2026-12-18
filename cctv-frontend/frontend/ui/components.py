"""Reusable cards, notifications, and chart styling for VisionPulse."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


SVG_ICONS: dict[str, str] = {
    "video": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2"/></svg>',
    "camera_lg": '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M23 7l-7 5 7 5v-10z"/><rect x="1" y="5" width="15" height="14" rx="2"/></svg>',
    "check": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    "frames": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="2.18"/><line x1="7" y1="2" x2="7" y2="22"/><line x1="17" y1="2" x2="17" y2="22"/></svg>',
    "activity": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    "people": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "alert": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
    "clock": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "box": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>',
    "shield": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
}


def esc(value: Any) -> str:
    """Escape text before inserting it into HTML."""
    return html.escape(str(value if value is not None else ""))


def _metric_value(card: dict[str, Any]) -> str:
    """Animate a short integer from its previous displayed value."""
    value = str(card.get("value", "0"))
    if not value.isascii() or not value.isdecimal() or len(value) > 8:
        return esc(value)

    key = "previous_metric_" + str(card.get("label", ""))
    previous = str(st.session_state.get(key, value))
    st.session_state[key] = value

    if previous == value or not previous.isdecimal():
        return esc(value)

    return (
        f'<span class="vp-transition-value" '
        f'style="--vp-old:{int(previous)};--vp-new:{int(value)}" '
        f'aria-label="{int(value)}"><span>{int(value)}</span></span>'
    )


def render_kpi_grid(cards: list[dict[str, Any]], columns: int = 6) -> None:
    grid_class = {
        6: "vp-kpi-grid-6",
        4: "vp-kpi-grid-4",
        3: "vp-kpi-grid-3",
    }.get(columns, "vp-kpi-grid-4")

    parts: list[str] = []
    for index, card in enumerate(cards):
        stagger = index % 6 + 1
        icon = SVG_ICONS.get(str(card.get("icon", "activity")), SVG_ICONS["activity"])
        highlight = " vp-kpi-card-gold" if card.get("highlight_gold") else ""
        pending = " vp-kpi-value-pending" if card.get("pending_ai") else ""

        parts.append(
            f'<div class="vp-kpi-card vp-card-stagger vp-stagger-{stagger}{highlight}">'
            f'<div class="vp-kpi-top">'
            f'<span class="vp-kpi-label">{esc(card.get("label", ""))}</span>'
            f'<span class="vp-kpi-icon">{icon}</span>'
            f'</div>'
            f'<div class="vp-kpi-value{pending}">{_metric_value(card)}</div>'
            f'<div class="vp-kpi-caption">{esc(card.get("subtitle", ""))}</div>'
            f'</div>'
        )

    st.markdown(
        f'<div class="{grid_class}">{"".join(parts)}</div>',
        unsafe_allow_html=True,
    )


def render_cctv_empty_viewport(
    title: str = "No Footage Available",
    subtitle: str = "Upload an MP4, AVI, MOV, or MKV CCTV clip to start OpenCV motion analysis.",
) -> None:
    st.markdown(
        f'<div class="vp-cctv-empty-16x9 vp-page-animate">'
        f'<div class="vp-cctv-cam-icon">{SVG_ICONS["camera_lg"]}</div>'
        f'<div style="font-family:var(--vp-font-heading);font-size:18px;'
        f'font-weight:600;color:#f7f4ef;">{esc(title)}</div>'
        f'<div style="font-size:13px;color:#c7b9ad;margin-top:6px;'
        f'max-width:380px;">{esc(subtitle)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_processing_summary_card(last_run: dict[str, Any] | None) -> None:
    if last_run:
        status = str(last_run.get("status", "Idle"))
        pill = "vp-pill-success" if status == "Completed" else "vp-pill-error"

        body = (
            f'<div style="font-size:14px;font-weight:600;color:#f7f4ef;">'
            f'{esc(last_run.get("filename", ""))}</div>'
            f'<div class="vp-mono" style="font-size:12px;color:#c7b9ad;margin-top:6px;">'
            f'Duration: {esc(last_run.get("processing_duration_sec", 0))}s  •  '
            f'Frames: {esc(last_run.get("frames_sampled", 0))}/'
            f'{esc(last_run.get("frames_total", 0))}  •  '
            f'Codec: {esc(last_run.get("output_codec", "N/A"))}'
            f'</div>'
        )
        badge = f'<span class="vp-pill {pill}">{esc(status)}</span>'
    else:
        body = (
            '<div style="font-size:13px;color:#c7b9ad;">'
            'Upload and process footage to see its analysis results.</div>'
        )
        badge = '<span class="vp-pill vp-pill-gold">Standby</span>'

    st.markdown(
        f'<div class="vp-card vp-page-animate">'
        f'<div class="vp-card-header">'
        f'<span class="vp-card-title">Processing Summary</span>{badge}'
        f'</div>{body}</div>',
        unsafe_allow_html=True,
    )


def render_recent_activity_card(logs_df: pd.DataFrame) -> None:
    if logs_df.empty:
        body = '<div style="font-size:13px;color:#c7b9ad;">No activity recorded yet.</div>'
        count_label = "0 events"
    else:
        items: list[str] = []

        for _, row in logs_df.iterrows():
            event_type = esc(row.get("event_type", "Event"))
            timestamp = esc(str(row.get("timestamp", ""))[:19])
            message = esc(row.get("message", ""))

            items.append(
                f'<div class="vp-vtimeline-item">'
                f'<span class="vp-vtimeline-dot"></span>'
                f'<div style="display:flex;justify-content:space-between;'
                f'align-items:center;flex-wrap:wrap;gap:8px;">'
                f'<span style="font-size:12.5px;font-weight:600;'
                f'color:#edc3a1;">{event_type}</span>'
                f'<span class="vp-mono" style="font-size:11px;'
                f'color:#a3978d;">{timestamp}</span>'
                f'</div>'
                f'<div style="font-size:12.5px;color:#f7f4ef;'
                f'margin-top:2px;">{message}</div></div>'
            )

        body = f'<div class="vp-vtimeline">{"".join(items)}</div>'
        count_label = f"{len(logs_df)} latest"

    st.markdown(
        f'<div class="vp-card vp-page-animate">'
        f'<div class="vp-card-header"><span class="vp-card-title">Recent Activity</span>'
        f'<span class="vp-mono" style="font-size:11px;color:#c7b9ad;">'
        f'{esc(count_label)}</span></div>{body}</div>',
        unsafe_allow_html=True,
    )


def _notification_level(item: dict[str, Any]) -> str:
    level = str(item.get("level", "info")).lower()
    return level if level in {"success", "warning", "error", "info"} else "info"


def render_notifications_panel_card(
    notifications: list[dict[str, Any]],
    unread_count: int,
) -> None:
    if not notifications:
        body = '<div style="font-size:13px;color:#c7b9ad;">No notifications yet.</div>'
    else:
        rows: list[str] = []

        for item in notifications:
            title = esc(item.get("title", "Alert"))
            timestamp = esc(str(item.get("timestamp", ""))[:19])
            message = esc(item.get("message", ""))

            rows.append(
                f'<div class="vp-notif-row vp-notif-{_notification_level(item)} vp-notif-animate">'
                f'<div style="display:flex;justify-content:space-between;'
                f'align-items:center;flex-wrap:wrap;gap:6px;">'
                f'<span style="font-size:12.5px;font-weight:600;'
                f'color:#f7f4ef;">{title}</span>'
                f'<span class="vp-mono" style="font-size:11px;'
                f'color:#a3978d;">{timestamp}</span></div>'
                f'<div style="font-size:12px;color:#c7b9ad;'
                f'margin-top:2px;">{message}</div></div>'
            )

        body = "".join(rows)

    st.markdown(
        f'<div class="vp-card vp-page-animate">'
        f'<div class="vp-card-header">'
        f'<span class="vp-card-title">System Notifications</span>'
        f'<span class="vp-pill vp-pill-gold" style="padding:2px 8px;'
        f'font-size:11px;">{esc(unread_count)} unread</span>'
        f'</div>{body}</div>',
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, description: str, badge: str = "Awaiting Data") -> None:
    st.markdown(
        f'<div class="vp-empty-box vp-page-animate">'
        f'<span class="vp-pill vp-pill-gold">{esc(badge)}</span>'
        f'<div class="vp-empty-title">{esc(title)}</div>'
        f'<div class="vp-empty-desc">{esc(description)}</div></div>',
        unsafe_allow_html=True,
    )


def render_skeleton_loader(rows: int = 3) -> None:
    bars = "".join(
        f'<div class="vp-skeleton" style="width:{94 - (index * 11) % 32}%;'
        f'margin-bottom:8px;"></div>'
        for index in range(rows)
    )
    st.markdown(f'<div class="vp-card">{bars}</div>', unsafe_allow_html=True)


def render_notification_card(item: dict[str, Any]) -> None:
    title = esc(item.get("title", "Notification"))
    timestamp = esc(str(item.get("timestamp", ""))[:19])
    message = esc(item.get("message", ""))
    category = esc(item.get("category", "System"))

    badge = (
        '<span class="vp-pill vp-pill-gold">UNREAD</span>'
        if not item.get("read", False)
        else '<span class="vp-pill">READ</span>'
    )

    st.markdown(
        f'<div class="vp-notif-row vp-notif-{_notification_level(item)} vp-notif-animate">'
        f'<div style="display:flex;justify-content:space-between;'
        f'align-items:center;flex-wrap:wrap;gap:8px;">'
        f'<span style="font-size:13.5px;font-weight:600;color:#f7f4ef;">{title}</span>'
        f'<span style="display:flex;align-items:center;flex-wrap:wrap;gap:8px;">'
        f'{badge}<span class="vp-mono" style="font-size:11.5px;'
        f'color:#c7b9ad;">{timestamp}</span></span></div>'
        f'<div style="font-size:13px;color:#c7b9ad;margin-top:4px;">{message}</div>'
        f'<div class="vp-mono" style="font-size:11px;color:#a3978d;'
        f'margin-top:4px;">Category: {category}</div></div>',
        unsafe_allow_html=True,
    )


def apply_visionpulse_plotly_theme(
    fig: go.Figure,
    title: str = "",
    height: int = 290,
) -> go.Figure:
    """Style charts without changing their data or axis labels."""
    fig.update_layout(
        height=height,
        paper_bgcolor="#171514",
        plot_bgcolor="#171514",
        colorway=["#edc3a1", "#bf8c71", "#a99ab4", "#8cae9f", "#e9a35e"],
        font=dict(family="Geist, sans-serif", color="#f7f1ea", size=12),
        margin=dict(l=48, r=20, t=50 if title else 24, b=44),
        legend=dict(
            bgcolor="#171514",
            bordercolor="#39312d",
            borderwidth=1,
            font=dict(size=11, color="#c7b9ad"),
        ),
        hoverlabel=dict(
            bgcolor="#2b211c",
            bordercolor="#af886e",
            font=dict(color="#f7f1ea"),
        ),
    )

    if title:
        fig.update_layout(
            title=dict(
                text=title,
                x=0.04,
                font=dict(family="Manrope, sans-serif", size=15, color="#f7f1ea"),
            ),
        )

    axis_style = dict(
        gridcolor="#352e2a",
        zerolinecolor="#493d36",
        tickfont=dict(size=11, color="#c7b9ad"),
        automargin=True,
    )
    fig.update_xaxes(**axis_style)
    fig.update_yaxes(**axis_style)

    old_accents = {"#58e2cc", "#61edd4", "#65dfcf"}
    for trace in fig.data:
        for attribute in ("line", "marker"):
            style = getattr(trace, attribute, None)
            color = getattr(style, "color", None)
            if isinstance(color, str) and color.lower() in old_accents:
                style.color = "#edc3a1"

    return fig


def format_file_size(num_bytes: int | float) -> str:
    size = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0:
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.2f} TB"