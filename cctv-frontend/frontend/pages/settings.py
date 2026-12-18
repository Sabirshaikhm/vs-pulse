"""VisionPulse dashboard settings."""

from __future__ import annotations

import streamlit as st

from frontend.api import config_manager, data_manager, notification_manager
from frontend.features import analysis
from frontend.ui import layout


def render() -> None:
    """Render application settings and the Telegram recipient form."""
    storage = analysis.call("storage")
    layout.render_page_header(
        title="Settings",
        subtitle="Manage appearance, OpenCV processing parameters, motion sensitivity, notifications, and local storage.",
        status_label=f"Storage · {storage}",
        status_type="gold",
    )

    current = config_manager.load_settings()

    with st.form("visionpulse_settings_form"):
        st.markdown(
            '<div class="vp-section-title">Appearance</div>',
            unsafe_allow_html=True,
        )
        v1, v2 = st.columns(2, vertical_alignment="center")

        with v1:
            theme_opts = [
                "Aurora",
                "Neon Lime",
                "Obsidian Gold",
                "Champagne Gold",
                "High-Contrast Amber",
            ]
            current_theme = current.get("theme_accent")
            theme_idx = theme_opts.index(current_theme) if current_theme in theme_opts else 0
            theme_accent = st.selectbox("Theme Accent Profile", theme_opts, index=theme_idx)

        with v2:
            reduced_motion = st.checkbox(
                "Reduced Motion (Disable CSS animations)",
                value=bool(current.get("reduced_motion", False)),
            )

        st.markdown(
            '<div class="vp-section-title" style="margin-top:12px;">Video Processing</div>',
            unsafe_allow_html=True,
        )
        p1, p2, p3 = st.columns(3)

        with p1:
            frame_sampling_rate = st.slider(
                "Frame Sampling Rate (1 in N frames)",
                min_value=1,
                max_value=15,
                value=int(current.get("frame_sampling_rate", 2)),
            )

        with p2:
            res_opts = list(config_manager.resolutions())
            current_resolution = current.get("processing_resolution")
            res_idx = res_opts.index(current_resolution) if current_resolution in res_opts else 1
            processing_resolution = st.selectbox("Processing Resolution", res_opts, index=res_idx)

        with p3:
            prev_opts = ["Side-by-Side", "Original", "Processed"]
            current_preview = current.get("preview_default_mode")
            prev_idx = prev_opts.index(current_preview) if current_preview in prev_opts else 0
            preview_default_mode = st.selectbox("Default Preview Mode", prev_opts, index=prev_idx)

        st.markdown(
            '<div class="vp-section-title" style="margin-top:12px;">Motion Sensitivity</div>',
            unsafe_allow_html=True,
        )
        m1, m2, m3 = st.columns(3)

        with m1:
            motion_sensitivity = st.slider(
                "Motion Sensitivity",
                min_value=5,
                max_value=100,
                value=int(current.get("motion_sensitivity", 25)),
            )

        with m2:
            algo_opts = ["Frame Differencing", "MOG2 Background Subtraction"]
            current_algorithm = current.get("motion_algorithm")
            algo_idx = algo_opts.index(current_algorithm) if current_algorithm in algo_opts else 0
            motion_algorithm = st.selectbox("Detection Algorithm", algo_opts, index=algo_idx)

        with m3:
            min_contour_area = st.number_input(
                "Min Contour Area (px²)",
                min_value=100,
                max_value=10000,
                step=50,
                value=int(current.get("min_contour_area", 500)),
            )

        m4, m5, m6 = st.columns(3, vertical_alignment="center")

        with m4:
            high_motion_threshold = st.number_input(
                "High Motion Alert Threshold (%)",
                min_value=1.0,
                max_value=80.0,
                step=0.5,
                value=float(current.get("high_motion_threshold", 12.0)),
            )

        with m5:
            exp_opts = ["CSV", "JSON", "Both"]
            current_export = current.get("export_format")
            exp_idx = exp_opts.index(current_export) if current_export in exp_opts else 2
            export_format = st.selectbox("Preferred Export Format", exp_opts, index=exp_idx)

        with m6:
            autoplay_preview = st.checkbox(
                "Autoplay Video Previews",
                value=bool(current.get("autoplay_preview", False)),
            )

        st.markdown(
            '<div class="vp-section-title" style="margin-top:12px;">Notifications</div>',
            unsafe_allow_html=True,
        )
        n1, n2, n3, n4, n5 = st.columns(5)

        with n1:
            notifications_enabled = st.checkbox(
                "Enable Alerts",
                value=bool(current.get("notifications_enabled", True)),
            )

        with n2:
            alert_on_upload = st.checkbox(
                "Upload Alerts",
                value=bool(current.get("alert_on_upload", True)),
            )

        with n3:
            alert_on_processing = st.checkbox(
                "Job Alerts",
                value=bool(current.get("alert_on_processing", True)),
            )

        with n4:
            alert_on_high_motion = st.checkbox(
                "High Motion",
                value=bool(current.get("alert_on_high_motion", True)),
            )

        with n5:
            alert_on_export = st.checkbox(
                "Export Alerts",
                value=bool(current.get("alert_on_export", True)),
            )

        vision = analysis.controls()

        if st.form_submit_button(
            "Save Settings",
            icon=":material/save:",
            type="primary",
            use_container_width=True,
        ):
            updated = config_manager.save_settings(
                {
                    "vision": vision,
                    "theme_accent": theme_accent,
                    "reduced_motion": reduced_motion,
                    "frame_sampling_rate": frame_sampling_rate,
                    "motion_sensitivity": motion_sensitivity,
                    "min_contour_area": min_contour_area,
                    "high_motion_threshold": high_motion_threshold,
                    "motion_algorithm": motion_algorithm,
                    "processing_resolution": processing_resolution,
                    "preview_default_mode": preview_default_mode,
                    "autoplay_preview": autoplay_preview,
                    "export_format": export_format,
                    "notifications_enabled": notifications_enabled,
                    "alert_on_upload": alert_on_upload,
                    "alert_on_processing": alert_on_processing,
                    "alert_on_high_motion": alert_on_high_motion,
                    "alert_on_export": alert_on_export,
                }
            )
            st.success(f"Settings saved to {storage} ({updated['updated_at']}).")
            st.rerun()

    st.subheader("Telegram recipients")
    saved_chat_ids = analysis.call("mobile_recipients.list")

    with st.form("vp_telegram_recipients_form"):
        chat_ids_text = st.text_area(
            "Telegram chat IDs",
            value="\n".join(saved_chat_ids),
            height=160,
            max_chars=200,
            help="Paste up to six private Telegram chat IDs, one per line.",
        )

        if st.form_submit_button(
            "Save Telegram recipients",
            icon=":material/save:",
        ):
            chat_ids = chat_ids_text.replace(",", " ").split()
            result = analysis.call("mobile_recipients.save", chat_ids)

            if result["ok"]:
                st.success(f"Saved {len(result['chat_ids'])} of 6 Telegram recipients.")
            else:
                st.error(result["message"])

    st.markdown(
        '<div class="vp-section-title" style="margin-top:16px;">Storage & Maintenance</div>',
        unsafe_allow_html=True,
    )
    r_col, d_col = st.columns(2, gap="medium")

    with r_col:
        with st.container(border=True, key="vp_pipeline_card"):
            st.markdown(
                '<div class="vp-card-header">'
                '<span class="vp-card-title">Restore Configuration</span>'
                '</div>'
                '<div style="font-size:12.5px;color:#A3A3A3;margin-bottom:10px;">'
                'Reset processing, sensitivity, and notification settings back to defaults.'
                '</div>',
                unsafe_allow_html=True,
            )

            if st.button(
                "Restore Default Settings",
                icon=":material/restart_alt:",
                use_container_width=True,
                key="settings_restore_defaults",
            ):
                config_manager.reset_settings()
                st.success("Default settings restored.")
                st.rerun()

    with d_col:
        with st.container(border=True, key="vp_chart_card"):
            st.markdown(
                '<div class="vp-card-header">'
                '<span class="vp-card-title">Clear Local Storage</span>'
                '</div>'
                '<div style="font-size:12.5px;color:#A3A3A3;margin-bottom:8px;">'
                'Permanently delete uploaded clips, processed outputs, exports, CSV logs, and notifications.'
                '</div>',
                unsafe_allow_html=True,
            )

            confirm_clear = st.checkbox(
                "Confirm permanent deletion of all local VisionPulse footage and telemetry.",
                value=False,
                key="confirm_clear_local_data",
            )

            if st.button(
                "Clear All Local Data",
                icon=":material/delete_forever:",
                disabled=not confirm_clear,
                use_container_width=True,
                key="btn_clear_local_data",
            ):
                removed = config_manager.clear_storage_directories()
                data_manager.reset_all_csvs()
                notification_manager.clear_notifications()
                config_manager.save_app_state(
                    {"selected_video_id": "", "last_processed_video_id": ""}
                )
                st.session_state["selected_video_id"] = ""
                st.session_state["ask_ai_history"] = []
                st.success(
                    f"Cleared local storage: {removed['uploads']} upload(s), "
                    f"{removed['processed']} processed file(s), "
                    f"{removed['exports']} export(s)."
                )
                st.rerun()