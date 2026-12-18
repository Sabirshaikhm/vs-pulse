"""Local job controls shared by Overview, monitoring and AI views."""
from uuid import uuid4

import streamlit as st

from frontend.api import call

ACTIVE = {"Starting","Running","Pausing","Paused","Stopping","Saving","Busy"}


def owner():
    return st.session_state.setdefault("analysis_owner",uuid4().hex)


def start(video_id, vision):
    result = call("jobs.start",video_id,vision,owner())
    if "error" in result:
        st.warning(result["error"])
    else:
        st.session_state["watch_job"] = True
        st.rerun()


def panel():
    watching = st.session_state.get("watch_job", False)

    @st.fragment(run_every=1.0 if watching else None)
    def display():
        job = call("jobs.status",owner())
        state = job["status"]
        if state == "Idle":
            return
        if state == "Busy":
            st.info("Another local session is analyzing a video.")
            return
        if watching and state not in ACTIVE:
            st.session_state["watch_job"] = False
            st.session_state.pop("latest_rule_report",None)
            st.rerun()
        if state not in ACTIVE:
            with st.container(key="vp_result"):
                info, dismiss = st.columns([5,1],vertical_alignment="center")
                info.write(f"**{state}** · {job['message']}")
                if dismiss.button("Reset",key="job_Reset",use_container_width=True):
                    call("jobs.control",owner(),job["job_id"],"Reset")
                    st.rerun(scope="app")
            return
        with st.container(border=True,key="vp_job"):
            frames,total = job["frames"],job["total"]
            st.markdown(f"**{state}** · {job['video_id']} · {frames:,} / {total or '—'} frames · "
                        f"{job['seconds']:.1f} s · {job['fps']:.1f} FPS")
            if state == "Running":
                st.markdown('<span class="vp-status-dot"></span> Analysis in progress',unsafe_allow_html=True)
            if state == "Starting":
                st.markdown('<div class="vp-skeleton"></div>',unsafe_allow_html=True)
            st.progress(min(.99,frames/max(total,1)),text=job["message"])
            actions = {"Running":["Pause","Stop"],"Starting":["Pause","Stop"],
                       "Paused":["Resume","Stop"],"Pausing":["Resume","Stop"],
                       "Saving":[],"Stopping":[]}.get(state,["Reset"])
            for col, action in zip(st.columns(2), actions):
                if col.button(action,key="job_"+action,use_container_width=True):
                    call("jobs.control",owner(),job["job_id"],action)
                    st.session_state["watch_job"] = action!="Reset"
                    st.rerun(scope="app")
    display()


def controls():
    info = call("models.status")
    current = info["settings"]
    st.subheader("Computer vision")
    if info.get("error_message"):
        st.warning(info["error_message"]+" Showing defaults. Save to repair these settings.")
    st.caption(f"Selected device: {info['device']} · GPU: {info['gpu'] or 'Unavailable'} · "
               f"Model status: {info['runtime']['status']}")
    if info["fallback"]:
        st.warning("CUDA unavailable. Using CPU.")
    missing = [k for k,v in info["weights"].items() if not v]
    if missing:
        st.warning("Missing weights: "+", ".join(missing)+". Run python -m backend.setup_models.")
    values = {}
    for title, fields in info["schema"].items():
        with st.expander(title):
            if title == "Inference":
                st.caption(
                    "Use YOLO11n for speed or YOLO11s for more detail. "
                    "An empty class selection enables every class supported by the model."
                )
            if title.startswith("Doorway"):
                st.caption("One two-way line. Set ROI edges and line as percentages of the frame. Increasing means right or down. Calibrate before using counts.")
            if title.startswith("Overlays"):
                st.caption("Blur masks detected heads only. Missed detections may expose faces. Originals stay unchanged.")
            cols = st.columns(2)
            for i,(name,spec) in enumerate(fields.items()):
                label = name.replace("_"," ").capitalize()
                value = current[name]
                col = cols[i%2]
                if isinstance(value,bool):
                    value = col.checkbox(label,value=value)
                elif isinstance(value,list):
                    value = col.multiselect(label,spec[1],default=value)
                elif len(spec)==2:
                    value = col.selectbox(label,spec[1],index=spec[1].index(value))
                else:
                    value = col.number_input(label,min_value=spec[1],max_value=spec[2],value=value,
                                             step=1 if isinstance(value,int) else .05)
                values[name] = value
    return values
