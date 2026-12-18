"""Live camera, plain-language recap, and downloadable checkpoints."""

from io import BytesIO
from xml.sax.saxutils import escape

import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from frontend.features import live
from frontend.ui import layout


def elapsed_label(seconds):
    minutes, seconds = divmod(int(seconds + 0.5), 60)
    return f"{minutes:02d}:{seconds:02d}"


def people_count(count):
    return "One person" if count == 1 else f"{count} people"


def describe_session(report):
    rows = sorted(report["timeline"], key=lambda row: row["seconds"])
    first = next((row for row in rows if row["people"] > 0), None)
    events = sorted(report["alerts"], key=lambda event: event["seconds"])
    checkpoints = [
        (event["seconds"], event["category"], event["message"])
        for event in events
    ]

    sentences = []
    if first:
        first_count = first["people"]
        first_time = elapsed_label(first["seconds"])
        verb = "was" if first_count == 1 else "were"
        sentences.append(
            f"Around {first_time}, {people_count(first_count).lower()} {verb} first visible."
        )
        checkpoints.append((
            first["seconds"],
            "People first visible",
            f"{people_count(first_count)} {verb} visible in the camera view.",
        ))

        peak = max(rows, key=lambda row: row["people"])
        if peak["people"] > first_count:
            peak_time = elapsed_label(peak["seconds"])
            sentences.append(
                f"By around {peak_time}, {peak['people']} people could be seen together."
            )
            checkpoints.append((
                peak["seconds"],
                "More people visible",
                f"The camera showed {peak['people']} people together.",
            ))
    elif report["totals"]["samples"]:
        sentences.append("The camera has yet to show anyone in this session.")
    else:
        sentences.append("The camera is still collecting its first measurements.")

    first_fight = next(
        (event for event in events if event["category"] == "Possible fight"),
        None,
    )
    if first_fight:
        time = elapsed_label(first_fight["seconds"])
        sentences.append(
            f"At {time}, the camera flagged a possible fight. {first_fight['message']}"
        )
    elif report["alert_counts"].get("Possible fight"):
        sentences.append("A possible fight was flagged earlier in the session.")
    elif events:
        first_event = events[0]
        time = elapsed_label(first_event["seconds"])
        sentences.append(
            f"At {time}, the camera logged {first_event['category'].lower()} for review."
        )
    else:
        sentences.append("There are no logged review events for this session.")

    checkpoints.sort(key=lambda row: row[0])
    return " ".join(sentences), [
        (elapsed_label(seconds), category, message)
        for seconds, category, message in checkpoints
    ]


def build_pdf(source, started, recap, checkpoint_rows, checkpoint_note):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title="VisionPulse Live Camera Summary",
        leftMargin=42,
        rightMargin=42,
        topMargin=44,
        bottomMargin=48,
    )
    body = styles["BodyText"]
    story = [
        Paragraph("VisionPulse Live Camera Summary", styles["Title"]),
        Paragraph(f"Camera: {escape(source)}", body),
        Paragraph(f"Session started (UTC): {escape(started)}", body),
        Spacer(1, 12),
        Paragraph("What happened", styles["Heading2"]),
        Paragraph(escape(recap), body),
        Spacer(1, 12),
        Paragraph("Event checkpoints", styles["Heading2"]),
        Paragraph(escape(checkpoint_note), body),
    ]

    if checkpoint_rows:
        headings = ["Elapsed time", "Event", "What the system observed"]
        cells = [[Paragraph(heading, styles["Heading4"]) for heading in headings]]

        for row in checkpoint_rows:
            cells.append([Paragraph(escape(value), body) for value in row])

        table = Table(
            cells,
            colWidths=[80, 135, document.width - 215],
            repeatRows=1,
        )
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF6")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                colors.white,
                colors.HexColor("#F5F7FA"),
            ]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.extend([Spacer(1, 8), table])

    def footer(canvas, document):
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(A4[0] - 42, 28, f"VisionPulse  |  {document.page}")

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


@st.fragment(run_every=5)
def render_live_summary():
    with st.container(border=True):
        st.subheader("Live summary")
        current = live.status()
        session_id = current.get("session_id")

        if not session_id:
            st.info(
                current["message"] if current["state"] == "error"
                else "Start the camera to see a running summary."
            )
            return

        try:
            report = live.call("live_camera.report", session_id)
        except live.API_ERRORS:
            st.warning("The session summary is temporarily unavailable.")
            return

        if report is None:
            st.info("Waiting for the camera session to be saved.")
            return

        session = report["session"]
        totals = report["totals"]
        event_count = sum(report["alert_counts"].values())

        st.caption(
            "Session ended · Final totals" if session["ended_at"]
            else "Session so far · Updates every 5 seconds"
        )

        frames, people, motion, alerts = st.columns(4)
        frames.metric("Frames analyzed", f"{totals['samples']:,}")
        people.metric(
            "Peak people visible",
            totals["peak_people"] if totals["samples"] else "–",
        )
        motion.metric(
            "Peak scene motion",
            f"{totals['peak_motion']:g}%" if totals["samples"] else "–",
        )
        alerts.metric("Review events", event_count)

        recap, checkpoints = describe_session(report)
        st.markdown("#### What happened")
        st.write(recap)

        note = (
            "Times are measured from the start of the session. "
            "Times for changes in the visible people count are approximate."
        )
        if event_count > len(report["alerts"]):
            note += (
                f" Showing the most recent {len(report['alerts'])} "
                f"of {event_count} review events."
            )
        if not checkpoints:
            note = "There are no checkpoints for this session yet."

        st.markdown("#### Event checkpoints")
        st.caption(note)

        if checkpoints:
            with st.expander("View event checkpoints", expanded=True):
                for elapsed, category, message in checkpoints:
                    st.write(f"**{elapsed} · {category}**")
                    st.write(message)

        if totals["samples"] or checkpoints:
            report_pdf = build_pdf(
                session["source"],
                session["started_at"],
                recap,
                checkpoints,
                note,
            )
            st.download_button(
                "Download summary PDF",
                data=report_pdf,
                file_name=f"visionpulse-summary-{session_id[:12]}.pdf",
                mime="application/pdf",
                on_click="ignore",
            )


def render():
    layout.render_page_header(
        "Live Camera",
        "Monitor your camera with YOLO object detection, people tracking, and scene motion.",
        status_label="Local camera",
        status_type="gold",
    )
    render_live_summary()
    live.render_monitor("live")