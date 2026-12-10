"""Analysis Results Workspace rendering components (7 structured tabs + exports)."""

from html import escape

import streamlit as st

from frontend.components.cards import render_metric_card
from frontend.components.forms import format_brief_as_text
from frontend.components.status_badges import priority_badge_html, status_badge_html
from frontend.services.api_client import APIError, BriefReadyAPIClient


def render_export_toolbar(client: BriefReadyAPIClient, detail: dict) -> None:
    """Render PDF, DOCX, and JSON download buttons plus Brief Editor shortcut."""
    aid = detail["id"]
    col1, col2, col3, col4 = st.columns([1.5, 1.2, 1.2, 1.2])
    with col1:
        if st.button("Open Brief Editor", type="primary", use_container_width=True, key=f"open_editor_{aid}"):
            st.session_state["selected_analysis_id"] = aid
            st.switch_page("pages/6_Brief_Editor.py")

    export_specs = [
        (col2, "pdf", "Download PDF", "application/pdf"),
        (col3, "docx", "Download DOCX", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        (col4, "json", "Download JSON", "application/json"),
    ]
    for col, fmt, label, mime in export_specs:
        with col:
            cache_key = f"export_cache_{aid}_{fmt}"
            if cache_key not in st.session_state:
                if st.button(f"Prepare {fmt.upper()}", key=f"prep_{fmt}_{aid}", use_container_width=True):
                    try:
                        with st.spinner(f"Generating {fmt.upper()}..."):
                            st.session_state[cache_key] = client.download_export(aid, fmt)
                        st.rerun()
                    except APIError as exc:
                        st.error(exc.message)
            else:
                st.download_button(
                    label=label,
                    data=st.session_state[cache_key],
                    file_name=f"briefready-analysis-{aid}.{fmt}",
                    mime=mime,
                    use_container_width=True,
                    key=f"dl_{fmt}_{aid}",
                )


def render_analysis_workspace(client: BriefReadyAPIClient, detail: dict) -> None:
    """Render the complete 7-tab Analysis Results Workspace."""
    counts = detail.get("counts", {})
    reqs = detail.get("requirements", [])
    confirmed = [r for r in reqs if r.get("status") == "confirmed"]
    unclear = [r for r in reqs if r.get("status") == "unclear"]
    missing = [r for r in reqs if r.get("status") == "missing"]
    ambiguous_phrases = detail.get("ambiguous_phrases", [])
    missing_decisions = detail.get("missing_decisions", [])
    questions = detail.get("client_questions", [])
    deliverables = detail.get("deliverables", [])

    title_display = detail.get("project_title") or f"Analysis #{detail['id']}"
    st.markdown(f"### {title_display}")
    st.caption(
        f"Created: {str(detail.get('created_at', ''))[:19].replace('T', ' ')} UTC  •  "
        f"Model: `{detail.get('model_name', '')}`"
    )

    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        render_metric_card("Confirmed", counts.get("confirmed", 0), "#166534")
    with m2:
        render_metric_card("Unclear", counts.get("unclear", 0), "#B45309")
    with m3:
        render_metric_card("Missing", counts.get("missing", 0), "#B91C1C")
    with m4:
        render_metric_card("Questions", counts.get("questions", 0), "#2563EB")
    with m5:
        render_metric_card(
            "Deliverables",
            f"{counts.get('deliverables_completed', 0)}/{counts.get('deliverables_total', 0)}",
            "#0F2744",
        )

    st.markdown("")
    render_export_toolbar(client, detail)
    st.markdown('<div class="br-divider"></div>', unsafe_allow_html=True)

    tabs = st.tabs(
        [
            "1. Overview",
            f"2. Confirmed ({len(confirmed)})",
            f"3. Unclear ({len(unclear)})",
            f"4. Missing ({len(missing)})",
            f"5. Client Questions ({len(questions)})",
            f"6. Deliverables ({len(deliverables)})",
            "7. Original Request",
        ]
    )

    # Tab 1: Overview
    with tabs[0]:
        st.markdown("#### Executive Summary")
        st.info(detail.get("summary", "No summary available."))

        col_left, col_right = st.columns(2)
        with col_left:
            st.markdown("#### Detected Ambiguous Phrases")
            if not ambiguous_phrases:
                st.caption("No ambiguous phrases flagged.")
            else:
                for item in ambiguous_phrases:
                    with st.container(border=True):
                        st.markdown(f"**\"{item['phrase']}\"**")
                        st.write(item["reason"])
                        st.caption(f"Clarification needed: {item['clarification']}")

        with col_right:
            st.markdown("#### Missing Project Decisions")
            if not missing_decisions:
                st.caption("No missing decisions flagged.")
            else:
                for item in missing_decisions:
                    with st.container(border=True):
                        st.markdown(
                            f"{priority_badge_html(item['importance'])} **{escape(item['decision'])}**",
                            unsafe_allow_html=True,
                        )
                        st.write(item["reason"])

        with st.expander("Copy Complete Structured Brief Text"):
            brief_text = format_brief_as_text(detail.get("project_title"), detail.get("project_brief", {}))
            st.code(brief_text, language=None)

    # Tab 2: Confirmed Requirements
    with tabs[1]:
        if not confirmed:
            st.info("No explicit confirmed requirements were identified in this request.")
        else:
            for req in confirmed:
                with st.expander(f"✓ {req['requirement_text']}  [{req['category']}]", expanded=True):
                    st.markdown(
                        f"{status_badge_html('confirmed')} &nbsp; **Category:** `{req['category']}`",
                        unsafe_allow_html=True,
                    )
                    if req.get("evidence_quote"):
                        st.markdown(
                            f'<div class="br-quote-box">"{escape(req["evidence_quote"])}"</div>',
                            unsafe_allow_html=True,
                        )
                    st.write(req["explanation"])

    # Tab 3: Unclear Requirements
    with tabs[2]:
        if not unclear:
            st.success("No unclear requirements detected.")
        else:
            for req in unclear:
                with st.expander(f"! {req['requirement_text']}  [{req['category']}]", expanded=True):
                    st.markdown(
                        f"{status_badge_html('unclear')} &nbsp; **Category:** `{req['category']}`",
                        unsafe_allow_html=True,
                    )
                    if req.get("evidence_quote"):
                        st.markdown(
                            f'<div class="br-quote-box">"{escape(req["evidence_quote"])}"</div>',
                            unsafe_allow_html=True,
                        )
                    st.write(f"**Why it is ambiguous:** {req['explanation']}")
                    if req.get("clarification_needed"):
                        st.write(f"**What needs clarification:** {req['clarification_needed']}")

    # Tab 4: Missing Information
    with tabs[3]:
        if not missing:
            st.success("No missing project decisions detected.")
        else:
            for req in missing:
                with st.expander(f"✕ {req['requirement_text']}  [{req['category']}]", expanded=True):
                    st.markdown(
                        f"{status_badge_html('missing')} &nbsp; **Category:** `{req['category']}`",
                        unsafe_allow_html=True,
                    )
                    st.write(req["explanation"])
                    if req.get("clarification_needed"):
                        st.caption(f"Decision needed: {req['clarification_needed']}")

    # Tab 5: Client Questions
    with tabs[4]:
        if not questions:
            st.info("No client clarification questions were generated.")
        else:
            for idx, q in enumerate(questions, start=1):
                with st.container(border=True):
                    st.markdown(
                        f"{priority_badge_html(q['priority'])} &nbsp; **Q{idx}. {escape(q['question'])}**",
                        unsafe_allow_html=True,
                    )
                    st.write(f"**Why it matters:** {q['reason']}")
                    if q.get("related_requirement"):
                        st.caption(f"Related requirement: {q['related_requirement']}")

            st.markdown("#### Copy Client Questions")
            formatted_questions = "\n".join(
                f"{idx}. [{q['priority'].upper()}] {q['question']} (Why: {q['reason']})"
                for idx, q in enumerate(questions, start=1)
            )
            st.caption("Click the copy icon in the top-right corner of the box below to copy all questions:")
            st.code(formatted_questions, language=None)

    # Tab 6: Deliverables Checklist
    with tabs[5]:
        if not deliverables:
            st.info(
                "No confirmed deliverables were explicitly specified by the client. "
                "BriefReady never invents deliverables from unclear requests."
            )
        else:
            st.caption("Track confirmed deliverables below. Changes are saved automatically.")
            for item in deliverables:
                did = item["id"]
                checked = st.checkbox(
                    f"**{item['title']}** — {item['description']}",
                    value=bool(item.get("is_completed")),
                    key=f"deliv_chk_{did}",
                )
                st.caption(f"Source confirmed requirement: {item['source_requirement']}")
                if checked != bool(item.get("is_completed")):
                    try:
                        client.toggle_deliverable(did, checked)
                        st.success("Deliverable status updated.")
                        st.rerun()
                    except APIError as exc:
                        st.error(f"Could not update deliverable: {exc.message}")

    # Tab 7: Original Client Request
    with tabs[6]:
        st.caption("Preserved verbatim as submitted by the user for direct evidence comparison.")
        st.text_area(
            "Original Client Message",
            value=detail.get("original_request", ""),
            height=280,
            disabled=True,
            label_visibility="collapsed",
        )
