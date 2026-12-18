"""Page 10: Alerts & Notifications — Persistent alert center with filtering and read/unread state."""

from __future__ import annotations

import streamlit as st

from frontend.api import call, notification_manager
from frontend.ui import components, layout
from frontend.features import sessions


def render() -> None:
    """Render the Alerts & Notifications management page."""
    unread = notification_manager.get_unread_count() + call("live_camera.alerts", False, 0)["unread"]
    layout.render_page_header(
        title="Alerts & Notifications",
        subtitle="Review live camera alerts, recorded events, and processing notifications.",
        status_label=f"{unread} Unread Alert{'s' if unread != 1 else ''}",
        status_type="warning" if unread > 0 else "success",
    )

    live_alerts()
    sessions.review()
    st.subheader("Notifications")
    f1, f2, f3 = st.columns([1, 1.3, 0.9], vertical_alignment="bottom")
    with f1:
        level_filter = st.selectbox("Severity Level", ["All", "Success", "Info", "Warning", "Error"], key="alert_lvl_filter")
    with f2:
        cat_filter = st.selectbox(
            "Category",
            ["All", *notification_manager.categories()],
            key="alert_cat_filter",
        )
    with f3:
        unread_only = st.checkbox("Unread Only", value=False, key="alert_unread_only")

    a1, a2, _ = st.columns([1, 1, 2])
    with a1:
        if st.button("Mark All Read", icon=":material/done_all:", use_container_width=True, key="alerts_mark_all"):
            count = notification_manager.mark_all_as_read()
            st.toast(f"Marked {count} notification(s) as read.")
            st.rerun()
    with a2:
        if st.button("Clear All", icon=":material/clear_all:", use_container_width=True, key="alerts_clear_all"):
            notification_manager.clear_notifications()
            st.toast("Cleared all notifications.")
            st.rerun()

    items = notification_manager.get_notifications(
        level_filter=level_filter,
        category_filter=cat_filter,
        unread_only=unread_only,
    )

    if not items:
        components.render_empty_state(
            title="No Notifications Found",
            description="Notifications appear automatically on video upload, invalid files, OpenCV runs, high motion bursts, and exports.",
            badge="All Clear",
        )
        return

    for item in items:
        n_col, b_col = st.columns([5.2, 1], vertical_alignment="center")
        with n_col:
            components.render_notification_card(item)
        with b_col:
            if not item.get("read", False):
                if st.button("Mark Read", icon=":material/check:", key=f"read_notif_{item['id']}", use_container_width=True):
                    notification_manager.mark_as_read(item["id"])
                    st.rerun()
            else:
                st.button("Read", key=f"done_notif_{item['id']}", disabled=True, use_container_width=True)



@st.fragment(run_every=3)
def live_alerts():
    st.subheader("Live camera alerts")
    unread_only = st.checkbox("Show unacknowledged", value=True, key="live_alert_unread")
    result = call("live_camera.alerts", unread_only, 30)
    st.caption(f"{result['unread']} unacknowledged · Showing up to 30 recent alerts.")
    options = {}
    for alert in result["items"]:
        acknowledged = alert["acknowledged_at"]
        components.render_notification_card({
            **alert, "title": alert["category"], "read": bool(acknowledged),
        })
        if not acknowledged:
            options[alert["id"]] = f"{alert['timestamp']} · {alert['category']} · {alert['id'][:6]}"
    if not result["items"]:
        st.info("No matching live camera alerts.")
    if options:
        choice, action = st.columns([2.5, 1], vertical_alignment="bottom")
        selected = choice.selectbox("Alert to acknowledge", list(options), format_func=options.get,
                                    key="live_acknowledge_id")
        if action.button("Acknowledge", key="live_acknowledge"):
            call("live_camera.acknowledge", selected)
            st.rerun(scope="app")
