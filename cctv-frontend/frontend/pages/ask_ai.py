"""Clip-scoped conversations with the local video assistant."""
import re

import streamlit as st

from frontend.ui import navigation
from frontend.api import data_manager, report_generator
from frontend.ui.components import esc


def _wave():
    """Two flowing ribbons around an animated iris. Decorative, not telemetry."""
    paths = "".join(
        f'<path d="M0 {88+i} C190 {5+i*4} 235 {218-i*5} 410 {87+i} '
        f'S690 {5+i*6} 840 {95-i} S1050 {185-i*6} 1200 {72+i}"/>'
        for i in range(0, 36, 2)
    )
    return (
        '<svg class="ask-wave" viewBox="0 0 1200 190" preserveAspectRatio="none" aria-hidden="true">'
        '<defs><linearGradient id="wave"><stop stop-color="#62fff0" stop-opacity="0"/>'
        '<stop offset=".29" stop-color="#57e9ff"/><stop offset=".54" stop-color="#87a8ff"/>'
        '<stop offset=".74" stop-color="#b899ff"/><stop offset="1" stop-color="#a18aff" stop-opacity="0"/>'
        '</linearGradient></defs><g fill="none" stroke="url(#wave)" stroke-width="1">'
        f'<g>{paths}</g><g transform="translate(1200 190) rotate(180)">{paths}</g></g></svg>'
    )


def _answer(question, video_id, video, summary):
    q = question.casefold()
    ai = summary.get("vision") or {}
    if any(k in q for k in ("entry", "entries", "exit", "andar", "bahar")):
        if ai.get("estimated") is None:
            return "Set up a doorway line in Settings and run AI analysis to measure entries and exits."
        return f"Entries: {ai['entries']} · Exits: {ai['exits']} · Estimated occupancy: {ai['estimated']}."
    if any(k in q for k in ("alert", "fall", "event", "incident")) and "motion" not in q:
        if "events" not in ai:
            return "Run AI analysis to check this video for possible events."
        events = ai["events"]
        if not events:
            return "No review events were flagged in this run."
        return "\n".join(f"{e['seconds']:.1f}s · {e['category']} · {e['review']}" for e in events[:10])
    if any(k in q for k in ("people","person","occupancy","log","aadmi","insaan")) and "object" not in q:
        if ai:
            return (f"Peak visible count: {ai['peak']}\nLast sample: {ai['latest']} people. "
                    "These are counts in individual frames, not unique visitors.")
        return "People counts need AI analysis. Open CCTV Monitoring and enable Include AI analysis."
    if "object" in q and "objects" in ai and "people" not in q:
        return "Object detections across samples:\n" + ("\n".join(
            f"{label.title()} · {count}" for label,count in sorted(ai["objects"].items(),key=lambda x:-x[1])
        ) or "No non-person objects detected.")
    if any(k in q for k in ("duration","resolution","kitni der","kitna lamba","clip details","specs","fps","frames","how long")):
        seconds = float(video["duration_sec"])
        return (f"Duration: {int(seconds//60)} min {seconds%60:.1f} sec · Resolution: {video['resolution']}\n"
                f"{int(float(video['frame_count'])):,} frames · {video['fps']} FPS")
    if "movement" in q or "harkat" in q:
        question = "When was peak motion?"
    answer = report_generator.answer_rule_based_question(question, video_id=video_id)
    return re.sub(r"\n_Source:.*", "", answer).replace("**","").replace("`","").strip()


def render():
    videos = data_manager.list_videos()
    with st.container(key="ask_workspace"):
        if videos.empty:
            st.markdown("## Ask AI")
            st.info("Upload a video to ask about its details, motion and detections.")
            if st.button("Open CCTV Monitoring", icon=":material/video_library:"):
                navigation.set_page("CCTV Monitoring")
                st.rerun()
            return

        clips = {str(r.video_id): r for _, r in videos.iterrows()}
        keys = list(clips)
        selected = st.session_state.get("selected_video_id")
        source, clear = st.columns([4,1], vertical_alignment="center")
        with source:
            vid = st.selectbox("Video source", keys, index=keys.index(selected) if selected in keys else 0,
                               format_func=lambda k: str(clips[k].original_filename),
                               key="ask_ai_video_ctx", label_visibility="collapsed")
        video = clips[vid]
        summary = data_manager.load_processing_summary_json(vid) or {}
        conversations = st.session_state.setdefault("clip_chats", {})
        for deleted in conversations.keys()-clips.keys():
            del conversations[deleted]
        history = conversations.setdefault(vid, [])
        st.session_state["ask_ai_history"] = history
        if clear.button("Clear chat", icon=":material/delete_sweep:", key="ask_ai_clear_btn",
                        use_container_width=True, disabled=not history):
            history.clear()
            st.rerun()

        if not history:
            st.markdown(
                '<div class="ask-hero">'+_wave()+
                '<div class="ask-iris"><i></i><i></i><i></i><b>✦</b></div>'
                '<div class="ask-kicker">VISIONPULSE &nbsp; / &nbsp; ASK AI</div>'
                '<h1>What would you like to <em>explore?</em></h1>'
                '<p>Ask about the selected clip or start with a question below.</p></div>',
                unsafe_allow_html=True)
        else:
            with st.container(height=min(365, 140 + 55 * len(history)), key="ask_thread", autoscroll=True):
                for msg in history:
                    user = msg["role"] == "user"
                    st.markdown(
                        f'<div class="ask-message {"ask-mine" if user else ""}">'
                        f'<strong>{"You" if user else "✦  VisionPulse"}</strong>'
                        f'<div>{esc(msg["content"])}</div></div>', unsafe_allow_html=True)

        with st.container(key="ask_composer"):
            prompt = st.chat_input("Ask about this video…", key="ask_prompt", max_chars=600)
            mode = "AI results" if summary.get("vision") else "Motion results" if summary else "Clip details"
            st.markdown(f'<div class="ask-info"><span>● &nbsp;{mode} available</span>'
                        f'<span>{esc(video.resolution)} &nbsp; / &nbsp; {esc(video.fps)} FPS</span></div>',
                        unsafe_allow_html=True)

        questions = [
            ("movie", "Clip details", "What is the duration and resolution?"),
            ("timeline", "Motion", "When was peak motion?"),
            ("groups", "People", "How many people were visible?"),
            ("category", "Objects", "Which objects were detected?"),
        ]
        if history:
            questions = questions[2:] + questions[:2]
        with st.container(key="ask_starters"):
            for i,(icon,title,question) in enumerate(questions):
                if i%2 == 0:
                    cols = st.columns(2)
                label = title if history else question
                if cols[i%2].button(label, icon=f":material/{icon}:", key=f"suggest_q_{i}", use_container_width=True):
                    prompt = question
        if not summary.get("vision"):
            if st.button("Open monitoring for AI analysis", icon=":material/arrow_forward:",key="ask_monitor"):
                st.session_state["selected_video_id"] = vid
                navigation.set_page("CCTV Monitoring")
                st.rerun()
        st.caption("Local, rule-based answers from this clip and its latest saved analysis.")
        if prompt and prompt.strip():
            with st.spinner("Checking this clip…"):
                reply = _answer(prompt.strip(),vid,video,summary)
            history.extend([{"role":"user","content":prompt.strip()},{"role":"assistant","content":reply}])
            st.rerun()
