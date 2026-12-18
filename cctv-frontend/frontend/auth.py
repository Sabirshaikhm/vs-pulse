import hashlib
import hmac
import html
import os
import sqlite3
from textwrap import dedent
from pathlib import Path

import streamlit as st


DB_PATH = Path(__file__).resolve().parents[1] / "data" / "accounts.db"
ASSETS = Path(__file__).resolve().parent / "assets"
ITERATIONS = 600_000


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(DB_PATH)

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            salt BLOB NOT NULL,
            password_hash BLOB NOT NULL
        )
    """)

    return db


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )


def register(name, email, password):
    salt = os.urandom(32)
    password_hash = hash_password(password, salt)

    try:
        db = connect()

        try:
            with db:
                db.execute(
                    """INSERT INTO users
                       (name, email, salt, password_hash)
                       VALUES (?, ?, ?, ?)""",
                    (name, email.lower(), salt, password_hash)
                )
        finally:
            db.close()

        return True

    except sqlite3.IntegrityError:
        return False


def login(email, password):
    db = connect()

    try:
        row = db.execute(
            """SELECT id, name, email, salt, password_hash
               FROM users WHERE email = ?""",
            (email.lower(),)
        ).fetchone()
    finally:
        db.close()

    if not row:
        return None

    user_id, name, email, salt, stored_hash = row

    if not hmac.compare_digest(
        hash_password(password, salt),
        stored_hash
    ):
        return None

    return {
        "id": user_id,
        "name": name,
        "email": email
    }


def update_name(user_id, name):
    db = connect()

    try:
        with db:
            db.execute(
                "UPDATE users SET name = ? WHERE id = ?",
                (name, user_id)
            )
    finally:
        db.close()


def change_password(user_id, email, old_password, new_password):
    user = login(email, old_password)

    if not user or user["id"] != user_id:
        return False

    salt = os.urandom(32)

    db = connect()

    try:
        with db:
            db.execute(
                """UPDATE users
                   SET salt = ?, password_hash = ?
                   WHERE id = ?""",
                (
                    salt,
                    hash_password(new_password, salt),
                    user_id
                )
            )
    finally:
        db.close()

    return True


def logout():
    st.session_state.pop("vp_user", None)
    st.session_state["vp_auth_page"] = "Login"
    st.session_state["vp_profile_open"] = False
    st.rerun()


def load_auth_styles():
    css = ASSETS / "auth.css"

    if css.is_file():
        st.markdown(
            f"<style>{css.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True
        )


def hero():
    st.html("""
    <style>
    .vp-visual {
        position: relative;
        width: 100%;
        height: clamp(360px, 78vh, 850px);
        overflow: hidden;
        isolation: isolate;
        border-radius: 26px;
        border: 1px solid rgba(142, 216, 245, .24);
        background:
            radial-gradient(ellipse at 35% 35%, #124c60, transparent 55%),
            radial-gradient(ellipse at 80% 40%, #302554, transparent 50%),
            linear-gradient(145deg, #102a3b, #071321);
        box-shadow: inset 0 1px 0 #ffffff22,
                    0 20px 50px #0005;
    }

    .vp-visual-grid {
        position: absolute;
        inset: 0;
        z-index: -1;
        background-image:
            linear-gradient(#8edbf015 1px, transparent 1px),
            linear-gradient(90deg, #8edbf015 1px, transparent 1px);
        background-size: 36px 36px;
        mask-image: linear-gradient(black, transparent);
    }

    .vp-visual-label {
        position: absolute;
        top: 22px;
        left: 24px;
        color: #77efdf;
        font: 600 11px Consolas, monospace;
        letter-spacing: 3px;
    }

    .vp-optics-stage {
        position: absolute;
        top: 9%;
        left: 7%;
        width: 86%;
        height: 61%;
        perspective: 900px;
    }

    .vp-optics-glow {
        position: absolute;
        inset: 5%;
        background: radial-gradient(
            ellipse,
            #26d9dd38,
            #9562ff20 40%,
            transparent 68%
        );
        filter: blur(18px);
    }

    .vp-optics-lens {
        position: absolute;
        left: 50%;
        top: 48%;
        width: clamp(120px, 15vw, 245px);
        aspect-ratio: 1;
        border-radius: 50%;
        border: 3px solid #52788d;
        background: repeating-radial-gradient(
            circle,
            #0d1e2b 0px,
            #0d1e2b 3px,
            #385465 4px,
            #0b1722 6px,
            #132b39 9px
        );
        box-shadow:
            5px 6px 0 #273d4d,
            10px 12px 0 #152735,
            15px 18px 0 #0b1924,
            22px 27px 0 #112330,
            28px 36px 36px #0008,
            -6px -5px 18px #4ae3dd40;
        animation: vpLensMotion 9s ease-in-out infinite;
    }

    .vp-optics-rim {
        position: absolute;
        inset: 10%;
        padding: 9%;
        border-radius: 50%;
        background: conic-gradient(
            #142734, #7193a5, #1a3446,
            #0b1723, #465d76, #142734
        );
        box-shadow: inset 0 0 12px #000a;
    }

    .vp-optics-glass {
        width: 100%;
        height: 100%;
        border-radius: 50%;
        display: grid;
        place-items: center;
        border: 2px solid #37596f;
        background:
            radial-gradient(ellipse at 30% 26%,
                #bdfff4, #3ae4dba0 9%, transparent 26%),
            radial-gradient(ellipse at 75% 69%,
                #9b79ffbc, transparent 30%),
            repeating-radial-gradient(circle,
                #030b16 0%,
                #0b1e32 19%,
                #34648d 22%,
                #101e33 25%,
                #176678 31%,
                #0a1728 36%);
        box-shadow: inset 0 0 22px #000b,
                    0 0 20px #4adee44a;
    }

    .vp-optics-core {
        width: 29%;
        aspect-ratio: 1;
        border-radius: 50%;
        background: radial-gradient(circle at 30% 25%,
            #325472, #030913 40%, #081524 70%, #244d70);
        border: 1px solid #497699;
    }

    @keyframes vpLensMotion {
        0%, 100% {
            transform: translate(-50%, -50%)
                translate3d(0, 0, 0)
                rotateX(10deg) rotateY(-20deg);
        }
        25% {
            transform: translate(-50%, -50%)
                translate3d(28px, -22px, 14px)
                rotateX(0deg) rotateY(12deg);
        }
        50% {
            transform: translate(-50%, -50%)
                translate3d(0, 18px, 0)
                rotateX(-12deg) rotateY(0deg);
        }
        75% {
            transform: translate(-50%, -50%)
                translate3d(-28px, -12px, 10px)
                rotateX(5deg) rotateY(-24deg);
        }
    }

    .vp-visual-copy {
        position: absolute;
        bottom: 0;
        left: 0;
        right: 0;
        padding: clamp(20px, 2.5vw, 40px);
        background: linear-gradient(transparent, #091724dd 38%);
    }

    .vp-visual-copy h1 {
        font: 800 clamp(28px, 3.3vw, 60px)/1.08
            "Segoe UI", Arial, sans-serif;
        letter-spacing: -.045em;
        color: #edf8ff;
        margin: 8px 0 12px;
    }

    .vp-visual-copy p {
        font: 15px/1.6 "Segoe UI", Arial, sans-serif;
        color: #b5cbd9;
        margin: 0;
        max-width: 430px;
    }

    @media (max-width: 760px) {
        .vp-visual { height: 320px; }
        .vp-optics-stage { top: 6%; height: 56%; }
        .vp-optics-lens { width: 110px; }
        .vp-visual-copy p { font-size: 13px; }
    }

    @media (prefers-reduced-motion: reduce) {
        .vp-optics-lens { animation: none; }
    }
    </style>

    <div class="vp-visual">
        <div class="vp-visual-grid"></div>

        <div class="vp-visual-label">
            VISIONPULSE / VISION STUDIO
        </div>

        <div class="vp-optics-stage">
            <div class="vp-optics-glow"></div>

            <div class="vp-optics-lens">
                <div class="vp-optics-rim">
                    <div class="vp-optics-glass">
                        <div class="vp-optics-core"></div>
                    </div>
                </div>
            </div>
        </div>

        <div class="vp-visual-copy">
            <h1>Intelligence in focus.</h1>
            <p>
                Your workspace for CCTV monitoring,
                video analytics and activity insights.
            </p>
        </div>
    </div>
    """)


def login_page():
    st.markdown("## Welcome back")

    st.markdown("""
        <div class="vp-auth-caption">
            Sign in to your VisionPulse workspace.
        </div>
    """, unsafe_allow_html=True)

    with st.form("vp_login_form"):
        email = st.text_input(
            "Email address",
            placeholder="you@example.com"
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password"
        )

        submitted = st.form_submit_button(
            "Sign in",
            type="primary",
            use_container_width=True
        )

    if submitted:
        user = login(email.strip(), password)

        if user:
            st.session_state["vp_user"] = user
            st.session_state["vp_profile_open"] = False
            st.rerun()
        else:
            st.error("Incorrect email or password.")

    st.markdown('<div class="vp-auth-divider"></div>',
                unsafe_allow_html=True)

    if st.button("Create an account", use_container_width=True):
        st.session_state["vp_auth_page"] = "Sign up"
        st.rerun()


def signup_page():
    st.markdown("## Create account")

    st.markdown("""
        <div class="vp-auth-caption">
            Set up your VisionPulse operator account.
        </div>
    """, unsafe_allow_html=True)

    with st.form("vp_signup_form"):
        name = st.text_input(
            "Full name",
            max_chars=80
        )

        email = st.text_input(
            "Email address",
            placeholder="you@example.com"
        )

        password = st.text_input(
            "Password",
            type="password"
        )

        confirm = st.text_input(
            "Confirm password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Create account",
            type="primary",
            use_container_width=True
        )

    if submitted:
        name = name.strip()
        email = email.strip().lower()

        if not name:
            st.error("Enter your name.")

        elif "@" not in email or "." not in email.split("@")[-1]:
            st.error("Enter a valid email address.")

        elif len(password) < 10:
            st.error("Use at least 10 characters for your password.")

        elif password != confirm:
            st.error("Passwords do not match.")

        elif register(name, email, password):
            st.session_state["vp_auth_page"] = "Login"
            st.session_state["vp_auth_notice"] = "Account created. Sign in to continue."
            st.rerun()

        else:
            st.error("An account with this email already exists.")

    if st.button("Back to sign in", use_container_width=True):
        st.session_state["vp_auth_page"] = "Login"
        st.rerun()


def profile_page(on_logout=None):
    user = st.session_state["vp_user"]

    load_auth_styles()

    with st.container(key="vp_profile_screen"):
        st.markdown("## Operator profile")

        with st.container(key="vp_profile_card"):
            initials = "".join(
                part[0].upper()
                for part in user["name"].split()[:2]
            )

            st.markdown(f"""
                <div class="vp-avatar">
                    {html.escape(initials)}
                </div>

                <div class="vp-profile-name">
                    {html.escape(user["name"])}
                </div>

                <div class="vp-profile-email">
                    {html.escape(user["email"])}
                </div>

                <div class="vp-auth-divider"></div>
            """, unsafe_allow_html=True)

            with st.form("vp_profile_form"):
                name = st.text_input(
                    "Display name",
                    value=user["name"],
                    max_chars=80
                )

                saved = st.form_submit_button(
                    "Save profile",
                    type="primary",
                    use_container_width=True
                )

            if saved:
                if name.strip():
                    update_name(user["id"], name.strip())
                    st.session_state["vp_user"]["name"] = name.strip()
                    st.success("Profile updated.")
                else:
                    st.error("Name cannot be empty.")

            with st.expander("Change password"):
                with st.form("vp_password_form"):
                    old = st.text_input(
                        "Current password",
                        type="password"
                    )

                    new = st.text_input(
                        "New password",
                        type="password"
                    )

                    confirm = st.text_input(
                        "Confirm new password",
                        type="password"
                    )

                    submitted = st.form_submit_button(
                        "Update password"
                    )

                if submitted:
                    if len(new) < 10 or new != confirm:
                        st.error("Check your new password and confirmation.")

                    elif change_password(
                        user["id"], user["email"], old, new
                    ):
                        st.success("Password updated.")

                    else:
                        st.error("Current password is incorrect.")

            if st.button("Back to dashboard", use_container_width=True):
                st.session_state["vp_profile_open"] = False
                st.query_params.pop("vp_profile", None)
                st.rerun()

            if st.button("Log out", use_container_width=True):
                (on_logout or logout)()


def require_login():
    load_auth_styles()

    if st.session_state.get("vp_user"):
        if st.session_state.get("vp_profile_open", False):
            profile_page()
            st.stop()

        return

    page = st.session_state.get("vp_auth_page", "Login")

    with st.container(key="vp_auth_screen"):
        left, right = st.columns(
    [1.25, 0.85],
    gap="large",
    vertical_alignment="center"
)

        with left:
            hero()

        with right:
            with st.container(key="vp_auth_card"):
                notice = st.session_state.pop("vp_auth_notice", None)

                if notice:
                    st.success(notice)

                if page == "Sign up":
                    signup_page()
                else:
                    login_page()

    st.stop()