"""Reusable forms for submitting client requests and editing 13-section project briefs."""

from typing import Any

import streamlit as st

from frontend.config import MAX_REQUEST_CHARS


def format_brief_as_text(title: str | None, brief: dict[str, Any]) -> str:
    """Convert the 13-section project brief dictionary into clean copyable text."""
    lines: list[str] = [f"PROJECT BRIEF: {title or 'Untitled Project'}", "=" * 60, ""]

    def add_scalar(heading: str, key: str) -> None:
        lines.append(heading)
        lines.append(str(brief.get(key) or "To be confirmed"))
        lines.append("")

    def add_list(heading: str, key: str) -> None:
        lines.append(heading)
        items = brief.get(key) or []
        if not items:
            lines.append("- To be confirmed")
        else:
            for item in items:
                lines.append(f"- {item}")
        lines.append("")

    add_scalar("1. PROJECT OVERVIEW", "overview")
    add_scalar("2. PROJECT OBJECTIVES", "objectives")
    add_scalar("3. TARGET USERS", "target_users")
    add_list("4. CONFIRMED SCOPE", "confirmed_scope")
    add_list("5. FUNCTIONAL REQUIREMENTS", "functional_requirements")
    add_list("6. TECHNICAL REQUIREMENTS", "technical_requirements")
    add_list("7. DELIVERABLES", "deliverables")
    add_list("8. RESPONSIBILITIES", "responsibilities")
    add_list("9. CONSTRAINTS AND DEPENDENCIES", "constraints")
    add_scalar("10. TIMELINE", "timeline")
    add_list("11. ACCEPTANCE CRITERIA", "acceptance_criteria")
    add_list("12. OPEN QUESTIONS", "open_questions")
    add_list("13. ITEMS TO BE CONFIRMED", "to_be_confirmed")

    return "\n".join(lines).strip()


def render_new_request_inputs() -> tuple[str, str, bool]:
    """Render the New Project Request form inputs and return (title, request_text, submitted)."""
    project_title = st.text_input(
        "Project Title (Optional)",
        placeholder="e.g., Acme Portfolio Website Redesign",
        max_chars=255,
        help="Leave blank to let BriefReady infer a concise title from the request.",
    )
    request_text = st.text_area(
        "Original Client Request *",
        height=260,
        max_chars=MAX_REQUEST_CHARS,
        placeholder=(
            "Paste the exact email, WhatsApp/Slack message, or notes from your client here...\n\n"
            "Example: 'Hi! We need a modern company website built quickly with Home, About, and "
            "Contact pages using Python and MySQL by 20 January.'"
        ),
    )
    char_count = len(request_text)
    st.markdown(
        f'<div class="br-char-count">{char_count:,} / {MAX_REQUEST_CHARS:,} characters</div>',
        unsafe_allow_html=True,
    )

    st.info(
        "Privacy Notice: Your original client message is preserved verbatim and is sent only "
        "to the configured AI inference provider for requirement analysis."
    )

    submitted = st.button("Analyze Request", type="primary", use_container_width=True)
    return project_title, request_text, submitted


def _lines_to_list(raw: str) -> list[str]:
    return [line.strip() for line in raw.splitlines() if line.strip()]


def render_brief_editor_form(analysis_id: int, brief: dict[str, Any]) -> dict[str, Any] | None:
    """Render all 13 editable brief sections and return updated dict on Save, else None."""
    with st.form(f"brief_editor_form_{analysis_id}"):
        st.caption(
            "Edit any section below. Multi-item sections treat each line as one bullet point."
        )

        col_a, col_b = st.columns(2)
        with col_a:
            overview = st.text_area(
                "1. Project Overview",
                value=brief.get("overview", "To be confirmed"),
                height=110,
            )
            objectives = st.text_area(
                "2. Project Objectives",
                value=brief.get("objectives", "To be confirmed"),
                height=110,
            )
            target_users = st.text_area(
                "3. Target Users",
                value=brief.get("target_users", "To be confirmed"),
                height=90,
            )
            timeline = st.text_input(
                "10. Timeline",
                value=brief.get("timeline", "To be confirmed"),
            )

        with col_b:
            confirmed_scope = st.text_area(
                "4. Confirmed Scope (one item per line)",
                value="\n".join(brief.get("confirmed_scope", [])),
                height=110,
            )
            functional_requirements = st.text_area(
                "5. Functional Requirements (one item per line)",
                value="\n".join(brief.get("functional_requirements", [])),
                height=110,
            )
            technical_requirements = st.text_area(
                "6. Technical Requirements (one item per line)",
                value="\n".join(brief.get("technical_requirements", [])),
                height=110,
            )

        col_c, col_d = st.columns(2)
        with col_c:
            deliverables = st.text_area(
                "7. Deliverables (one item per line)",
                value="\n".join(brief.get("deliverables", [])),
                height=110,
            )
            responsibilities = st.text_area(
                "8. Responsibilities (one item per line)",
                value="\n".join(brief.get("responsibilities", [])),
                height=110,
            )
            constraints = st.text_area(
                "9. Constraints and Dependencies (one item per line)",
                value="\n".join(brief.get("constraints", [])),
                height=110,
            )

        with col_d:
            acceptance_criteria = st.text_area(
                "11. Acceptance Criteria (one item per line)",
                value="\n".join(brief.get("acceptance_criteria", [])),
                height=110,
            )
            open_questions = st.text_area(
                "12. Open Questions (one item per line)",
                value="\n".join(brief.get("open_questions", [])),
                height=110,
            )
            to_be_confirmed = st.text_area(
                "13. Items To Be Confirmed (one item per line)",
                value="\n".join(brief.get("to_be_confirmed", [])),
                height=110,
            )

        saved = st.form_submit_button("Save Project Brief", type="primary", use_container_width=True)
        if not saved:
            return None

        return {
            "overview": overview.strip() or "To be confirmed",
            "objectives": objectives.strip() or "To be confirmed",
            "target_users": target_users.strip() or "To be confirmed",
            "confirmed_scope": _lines_to_list(confirmed_scope),
            "functional_requirements": _lines_to_list(functional_requirements),
            "technical_requirements": _lines_to_list(technical_requirements),
            "deliverables": _lines_to_list(deliverables),
            "responsibilities": _lines_to_list(responsibilities),
            "constraints": _lines_to_list(constraints),
            "timeline": timeline.strip() or "To be confirmed",
            "acceptance_criteria": _lines_to_list(acceptance_criteria),
            "open_questions": _lines_to_list(open_questions),
            "to_be_confirmed": _lines_to_list(to_be_confirmed),
        }
