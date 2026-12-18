from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


INTRO_FOLDER = Path(__file__).resolve().parent / "assets" / "intro"

camera_intro = components.declare_component(
    "vp_lens_intro",
    path=str(INTRO_FOLDER),
)


def show_intro() -> bool:
    if st.session_state.get("vp_intro_complete", False):
        return False

    if st.query_params.get("intro") == "0":
        st.session_state["vp_intro_complete"] = True
        return False

    st.markdown(
        """
        <style>
        .st-key-vp_intro_screen,
        iframe[title$="vp_lens_intro"] {
            position: fixed !important;
            inset: 0 !important;
            width: 100% !important;
            height: 100vh !important;
            height: 100dvh !important;
            max-width: none !important;
            max-height: none !important;
            border: 0 !important;
            background: #08090b;
            z-index: 99999 !important;
        }

        .st-key-vp_intro_screen iframe {
            width: 100% !important;
            height: 100vh !important;
            height: 100dvh !important;
            border: 0 !important;
        }

        .stApp:has(.st-key-vp_intro_screen) [data-testid="stHeader"],
        .stApp:has(.st-key-vp_intro_screen) [data-testid="stSidebar"] {
            display: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="vp_intro_screen"):
        result = camera_intro(key="vp_camera_entry", default=None)

    if result in ("finished", "skipped"):
        st.session_state["vp_intro_complete"] = True
        st.query_params["intro"] = "0"
        st.rerun()

    return True