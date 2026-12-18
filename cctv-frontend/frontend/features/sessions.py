"""Saved clip analyses, human review and local exports."""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.api import call, local_url


def select(key, video_id=None):
    records = call("sessions.history",video_id)
    if not records:
        return None
    labels = {x["run_id"]:f"{x['started']} · {x['filename']} · {x['run_id']}" for x in records}
    run = st.selectbox("Analysis session",list(labels),format_func=labels.get,key=key)
    return call("sessions.get",run)


def archive(video_id):
    st.subheader("Analysis history")
    s = select("archive_"+video_id,video_id)
    if not s:
        st.caption("Completed runs for this clip will appear here.")
        return
    run = s["run_id"]
    st.caption(f"{s['ai_status']} · {s['frames_total']} frames · {s['processing_fps']} FPS")
    with st.expander("Saved video and exports"):
        url = local_url(run,"video")
        if url:
            st.video(url)
            st.link_button("Download annotated video",local_url(run,"video",True))
        st.download_button("Session JSON",json.dumps(s,indent=2),run+".json","application/json")
        ai = s.get("vision") or {}
        tables = ["metrics","motion"]
        if ai:
            tables += ["detections","timeline","tracks","crossings","activity_history","events"]
        cols = st.columns(3)
        for i,table in enumerate(tables):
            url = local_url(run,table,True)
            if url:
                cols[i%3].link_button(table.replace("_"," ").title()+" CSV",url)
    if s.get("vision"):
        with st.expander("Session analytics"):
            analytics(s)
    with st.expander("Delete saved analysis"):
        confirm = st.checkbox("Delete this run and its output files, keeping the original upload",key="confirm_"+run)
        if st.button("Delete session",disabled=not confirm,key="remove_"+run):
            if call("sessions.remove",run):
                st.session_state.pop("latest_rule_report",None)
                st.rerun()


def review():
    st.subheader("Possible events")
    s = select("review_session")
    if not s:
        st.caption("Run AI analysis to review detected events.")
        return
    events = (s.get("vision") or {}).get("events",[])
    if not events:
        st.caption("No review events in this session.")
        return
    st.caption("Heuristic suggestions require human review. Scores measure rule support, not probability.")
    category = st.selectbox("Event type",["All"]+sorted({e["category"] for e in events}))
    statuses = ["Needs review","Confirmed","Dismissed"]
    state = st.selectbox("Review filter",["All"]+statuses)
    for e in events:
        if category not in ("All",e["category"]) or state not in ("All",e["review"]):
            continue
        key = e["event_id"]
        with st.expander(f"{e['seconds']:.1f} s · {e['category']} · {e['review']}"):
            st.write(e["description"])
            st.caption(f"Duration {e['duration']} s · Rule support {e['heuristic_score']:.2f} · {key}")
            if e.get("evidence"):
                url = local_url(s["run_id"],key)
                if url:
                    st.image(url)
            choice = st.selectbox("Review status",statuses,index=statuses.index(e["review"]),key="decision_"+key)
            if st.button("Save review",key="review_"+key):
                call("sessions.modify",s["run_id"],"review",key,choice)
                st.rerun()


def analytics(s):
    ai = s["vision"]
    if "density" not in ai:
        st.caption("Run a new analysis for detailed analytics.")
        return
    run = s["run_id"]
    st.caption(f"{ai['detector']} · {ai['device']} · {ai['inference_ms']} ms per AI sample · "
               f"{s['processing_fps']} processing FPS · {s['frames_sampled']} samples")
    df = pd.DataFrame(ai["timeline"])
    st.line_chart(df,x="seconds",y=["people","active"]+(["estimate"] if ai["estimated"] is not None else []))
    if ai["estimated"] is not None:
        st.write(f"Entries {ai['entries']} · Exits {ai['exits']} · Peak estimate {ai['estimated_peak']} · Average estimate {ai['estimated_average']}")
        if ai["crossings"]:
            st.dataframe(ai["crossings"],hide_index=True)
    for col,metric,title in zip(st.columns(2),["activities","objects"],["Activity samples","Object detections"]):
        col.markdown("**"+title+"**")
        if ai[metric]:
            col.bar_chart(pd.Series(ai[metric],name=title),color="#58e2cc")
        else:
            col.caption("No matching samples")
    st.caption("Movement per sample in image pixels. The camera is not calibrated for physical speed.")
    st.line_chart(df,x="seconds",y="pixels",color="#58e2cc")
    for col,(name,grid) in zip(st.columns(2),ai["density"].items()):
        fig = px.imshow(grid, color_continuous_scale="Inferno",zmin=0,zmax=1,
                        title=name.title()+" density",labels={"x":"Column","y":"Row","color":"Relative"})
        fig.update_layout(margin=dict(l=0,r=0,t=45,b=0),height=300)
        col.plotly_chart(fig,key=name+run)
        if name=="occupancy" and max(map(max,grid))>0:
            peak = max((v,x,y) for y,row in enumerate(grid) for x,v in enumerate(row))
            col.caption(f"Most occupied grid cell: column {peak[1]}, row {peak[2]}")
    if ai["density"] and st.button("Reset saved heatmaps",key="clear_maps_"+run):
        call("sessions.modify",run,"reset_density")
        st.rerun()
    if ai["events"]:
        st.markdown("**Event timeline**")
        st.dataframe(pd.DataFrame(ai["events"]).sort_values("seconds"),hide_index=True)
