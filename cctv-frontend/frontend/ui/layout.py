"""Shared application shell: CSS/animation injection, 240px sidebar, and 60px top bar."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from frontend.api import call, config_manager, data_manager, notification_manager
from frontend.ui import components, navigation

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"


def inject_theme_assets() -> None:
    """Load the dashboard styles in their intended order."""
    css_parts: list[str] = []

    for filename in ("styles.css", "animations.css", "studio.css"):
        path = ASSETS_DIR / filename
        if path.is_file():
            css_parts.append(path.read_text(encoding="utf-8"))

    settings = config_manager.load_settings()
    if settings.get("reduced_motion", False):
        css_parts.append(
            "*, *::before, *::after { "
            "animation: none !important; transition: none !important; }"
        )

    st.markdown(
        f"<style>{''.join(css_parts)}</style>",
        unsafe_allow_html=True,
    )



def render_sidebar() -> str:
    """Render the 240px collapsible VisionPulse sidebar with 11 pages and backend status."""
    current_page = navigation.init_navigation_state()
    unread_count = notification_manager.get_unread_count()
    logo_path = ASSETS_DIR / "logo.svg"
    logo_svg = logo_path.read_text(encoding="utf-8") if logo_path.is_file() else ""

    with st.sidebar:
        st.markdown(
            f'<div class="vp-brand-card">'
            f'<div class="vp-brand-logo">{logo_svg}</div>'
            f'<div>'
            f'<div class="vp-brand-title">VisionPulse</div>'
            f'<div class="vp-brand-tagline">VISION STUDIO</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        last_group = ""
        for page in navigation.PAGES:
            name = page["name"]
            group = page["group"]
            if group != last_group:
                st.markdown(
                    f'<div class="vp-nav-category">{components.esc(group)}</div>',
                    unsafe_allow_html=True,
                )
                last_group = group

            label = name
            if name == "Alerts & Notifications" and unread_count > 0:
                label = f"Alerts ({unread_count})"

            btn_type = "primary" if name == current_page else "secondary"
            if st.button(
                label,
                key=f"nav_{name}",
                type=btn_type,
                icon=page["icon"],
                use_container_width=True,
            ):
                navigation.set_page(name)
                st.rerun()

        st.markdown(
            '<div class="vp-sidebar-footer">'
            '<div class="vp-sidebar-status-line">'
            '<span class="vp-status-dot"></span>'
            '<span>Local processing</span>'
            '</div>'
            '<div class="vp-sidebar-status-line" style="margin-top:4px;">'
            '<span class="vp-status-dot-gold"></span>'
            '<span>YOLO · ByteTrack</span>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    return navigation.init_navigation_state()


@st.fragment(run_every=3)
def render_alert_button() -> None:
    unread = notification_manager.get_unread_count() + call("live_camera.alerts", False, 0)["unread"]
    if st.button(
        str(unread), key="topbar_notif_btn", icon=":material/notifications:",
        help="Alerts & Notifications", use_container_width=True,
    ):
        navigation.set_page("Alerts & Notifications")
        st.rerun(scope="app")


def render_top_bar(current_page: str, operator_name: str, on_logout) -> None:
    """Render the 60px top navigation bar inside a clean Streamlit container."""
    group = navigation.get_page_group(current_page).title()
    videos_count = len(data_manager.list_videos())

    with st.container(border=True, key="vp_topbar"):
        c_bread, c_search, c_status, c_notif, c_prof = st.columns(
            [1.9, 1.8, 1.05, 0.7, 0.7],
            gap="small",
            vertical_alignment="center",
        )

        with c_bread:
            st.markdown(
                f'<div class="vp-breadcrumb">'
                f'<span>VisionPulse</span>'
                f'<span style="color:#525252;">/</span>'
                f'<span>{components.esc(group)}</span>'
                f'<span style="color:#525252;">/</span>'
                f'<span class="vp-breadcrumb-active">{components.esc(current_page)}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        with c_search:
            query = st.text_input(
                "Global Search",
                placeholder="Search workspace…",
                label_visibility="collapsed",
                key="vp_global_search",
            )

        with c_status:
            st.markdown(
                f'<div style="display:flex;align-items:center;justify-content:center;">'
                f'<span class="vp-pill vp-pill-success">'
                f'<span class="vp-status-dot"></span>'
                f'Local · {videos_count} Clip{"s" if videos_count != 1 else ""}'
                f'</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        with c_notif:
            render_alert_button()

        with c_prof:
            with st.popover(
                "Account",
                icon=":material/account_circle:",
                use_container_width=True,
            ):
                st.text(operator_name)
                st.caption("Operator Console")

                if st.button(
                    "My Profile",
                    icon=":material/person:",
                    key="topbar_open_profile",
                    use_container_width=True,
                ):
                    st.session_state["vp_profile_open"] = True
                    st.rerun()

                if st.button(
                    "Open Settings",
                    icon=":material/settings:",
                    key="topbar_open_settings",
                    use_container_width=True,
                ):
                    navigation.set_page("Settings")
                    st.rerun()

                st.divider()

                if st.button(
                    "Log Out",
                    icon=":material/logout:",
                    key="topbar_logout",
                    use_container_width=True,
                ):
                    on_logout()

        if query and query.strip():
            q_low = query.strip().lower()
            matching_pages = [p for p in navigation.PAGE_NAMES if q_low in p.lower()]
            vids_df = data_manager.list_videos()
            matching_vids = (
                vids_df[vids_df["original_filename"].astype(str).str.lower().str.contains(q_low, regex=False)]
                if not vids_df.empty
                else vids_df
            )
            s_left, s_right = st.columns([3.2, 1.0], vertical_alignment="center")
            with s_left:
                hits: list[str] = []
                if matching_pages:
                    hits.append(f"Pages: {', '.join(matching_pages[:3])}")
                if not matching_vids.empty:
                    hits.append(f"Videos: {', '.join(matching_vids['original_filename'].astype(str).head(3).tolist())}")
                st.caption("Search: " + (" | ".join(hits) if hits else "No matching pages or clips."))
            with s_right:
                if matching_pages and st.button(
                    f"Go to {matching_pages[0]}",
                    key="topbar_search_jump",
                    use_container_width=True,
                ):
                    navigation.set_page(matching_pages[0])
                    st.rerun()


def render_page_header(
    title: str,
    subtitle: str,
    status_label: str = "OpenCV Engine Active",
    status_type: str = "success",
) -> None:
    """Render a consistent compact page title header across pages."""
    pill_cls = {
        "success": "vp-pill-success",
        "warning": "vp-pill-warning",
        "error": "vp-pill-error",
        "gold": "vp-pill-gold",
    }.get(status_type, "vp-pill-gold")
    dot_cls = "vp-status-dot" if status_type == "success" else "vp-status-dot-gold"

    st.markdown(
        f'<div class="vp-page-animate" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;padding-bottom:14px;margin-bottom:20px;border-bottom:1px solid #292929;">'
        f'<div>'
        f'<h1 class="vp-page-title">{components.esc(title)}</h1>'
        f'<p class="vp-page-subtitle">{components.esc(subtitle)}</p>'
        f'</div>'
        f'<span class="vp-pill {pill_cls}"><span class="{dot_cls}"></span>{components.esc(status_label)}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
