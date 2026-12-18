"""Limit connected-camera access to operators with the workspace code."""
from contextlib import closing
import hashlib
import hmac
import os

import streamlit as st

from frontend.auth import connect


def require_workspace(user):
    code = os.environ.get("VISIONPULSE_WORKSPACE_CODE", "").strip()
    if not code:
        if os.environ.get("VISIONPULSE_CAMERA_KEY", "").strip():
            st.error("The connected camera needs a workspace code configured on Render.")
            st.stop()
        return

    user_id = user["id"]
    proof = hmac.new(code.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()
    with closing(connect()) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS workspace_access (
                user_id INTEGER PRIMARY KEY, proof TEXT NOT NULL
            )
        """)
        row = db.execute("SELECT proof FROM workspace_access WHERE user_id = ?", (user_id,)).fetchone()
    if row and hmac.compare_digest(row[0], proof):
        return

    st.subheader("VisionPulse workspace access")
    with st.form("vp_workspace_access"):
        supplied = st.text_input("Workspace code", type="password")
        submitted = st.form_submit_button("Open workspace", type="primary")
    if submitted:
        if hmac.compare_digest(code.encode(), supplied.encode()):
            with closing(connect()) as db, db:
                db.execute("INSERT OR REPLACE INTO workspace_access VALUES (?, ?)", (user_id, proof))
            st.rerun()
        st.error("That workspace code is incorrect.")

    st.stop()
