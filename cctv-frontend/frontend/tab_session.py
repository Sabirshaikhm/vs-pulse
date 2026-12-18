"""Restore a signed-in Streamlit session when the same browser tab reloads."""

from contextlib import closing
from hashlib import sha256
from pathlib import Path
import re
import secrets
import time

import streamlit as st
import streamlit.components.v1 as components

from frontend.auth import connect


MAX_AGE = 8 * 60 * 60
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
bridge = components.declare_component(
    "vp_tab_storage",
    path=str(Path(__file__).parent / "assets" / "tab_session"),
)


def database():
    db = connect()
    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS browser_sessions (
                digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            )
        """)
        db.execute("""
            CREATE TRIGGER IF NOT EXISTS browser_sessions_on_password_change
            AFTER UPDATE OF password_hash ON users
            BEGIN
                DELETE FROM browser_sessions WHERE user_id = OLD.id;
            END
        """)
        return db
    except Exception:
        db.close()
        raise


def digest(value):
    return sha256(value.encode("ascii")).hexdigest()


def issue(user_id):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with closing(database()) as db, db:
        db.execute("DELETE FROM browser_sessions WHERE expires_at <= ?", (now,))
        db.execute(
            "INSERT INTO browser_sessions VALUES (?, ?, ?)",
            (digest(token), user_id, now + MAX_AGE),
        )
    return token


def lookup(token):
    if not isinstance(token, str) or TOKEN.fullmatch(token) is None:
        return None

    with closing(database()) as db:
        row = db.execute("""
            SELECT users.id, users.name, users.email
            FROM browser_sessions JOIN users ON users.id = browser_sessions.user_id
            WHERE browser_sessions.digest = ? AND browser_sessions.expires_at > ?
        """, (digest(token), int(time.time()))).fetchone()

    return {"id": row[0], "name": row[1], "email": row[2]} if row else None


def revoke():
    token = st.session_state.get("vp_browser_token")
    if token:
        with closing(database()) as db, db:
            db.execute("DELETE FROM browser_sessions WHERE digest = ?", (digest(token),))


def set_identity(user, token):
    state = st.session_state
    state["vp_user"] = user
    state["vp_browser_token"] = token
    state["vp_live_owner"] = digest("live:" + token)
    state["analysis_owner"] = digest("job:" + token)


def queue(action, token=None):
    st.session_state["vp_browser_command"] = {
        "action": action,
        "nonce": secrets.token_hex(12),
        "token": token,
    }


def remember(user):
    token = issue(user["id"])
    set_identity(user, token)
    queue("write", token)


def sync():
    state = st.session_state
    if not state.get("vp_browser_ready") and "vp_browser_command" not in state:
        queue("read")

    command = state.get("vp_browser_command")
    if command:
        result = bridge(**command, key="vp_tab_storage", default=None)
        if not isinstance(result, dict) or result.get("nonce") != command["nonce"]:
            st.stop()

        state.pop("vp_browser_command", None)
        state["vp_browser_ready"] = True

        if command["action"] == "read" and result.get("ok"):
            token = result.get("token")
            user = lookup(token)
            if user:
                set_identity(user, token)
                state["vp_restore_activity"] = True

        if command["action"] == "write" and not result.get("ok"):
            st.warning("Browser storage is blocked. Reloading this tab will require sign-in.")

        return True

    token = state.get("vp_browser_token")
    if token:
        user = lookup(token)
        if user is None:
            return False
        state["vp_user"] = user

    return True
