"""VisionPulse public website integration."""

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


ROOT = Path(__file__).resolve().parents[1]

WEBSITE_FOLDER = ROOT / "website"


website_component = components.declare_component(
    "visionpulse_website",
    path=str(WEBSITE_FOLDER),
)


def render():

    if not (WEBSITE_FOLDER / "index.html").is_file():

        st.error(
            "Website not found. Check website/index.html."
        )

        st.stop()


    st.markdown(
        """
        <style>

        /* Hide Streamlit navigation */

        .stApp:has(.st-key-vp_public_website)
        [data-testid="stHeader"],

        .stApp:has(.st-key-vp_public_website)
        [data-testid="stSidebar"],

        .stApp:has(.st-key-vp_public_website)
        [data-testid="stToolbar"],

        .stApp:has(.st-key-vp_public_website)
        footer {

            display: none !important;

        }


        /* Remove Streamlit default spacing */

        .stApp:has(.st-key-vp_public_website)
        .block-container {

            max-width: none !important;

            padding: 0 !important;

            margin: 0 !important;

        }


        /* Prevent double scrolling */

        .stApp:has(.st-key-vp_public_website)
        [data-testid="stMain"] {

            overflow: hidden !important;

        }


        /* Website container */

        .st-key-vp_public_website {

            position: fixed !important;

            inset: 0 !important;

            width: 100% !important;

            height: 100vh !important;

            height: 100dvh !important;

            max-width: none !important;

            max-height: none !important;

            padding: 0 !important;

            margin: 0 !important;

            border: none !important;

            overflow: hidden !important;

            background: #090909;

            z-index: 99999 !important;

        }


        /* Website iframe */

        .st-key-vp_public_website iframe {

            display: block !important;

            position: absolute !important;

            inset: 0 !important;

            width: 100% !important;

            height: 100vh !important;

            height: 100dvh !important;

            max-width: none !important;

            max-height: none !important;

            border: none !important;

            padding: 0 !important;

            margin: 0 !important;

            pointer-events: auto !important;

        }

        </style>
        """,
        unsafe_allow_html=True,
    )


    with st.container(key="vp_public_website"):

        result = website_component(

            auth_error=st.session_state.get(
                "vp_auth_error",
                ""
            ),

            key="vp_website_component",

            default=None,

        )


    return result