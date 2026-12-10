"""Export service for generating PDF, DOCX, and structured JSON project briefs."""

from datetime import datetime, timezone
from io import BytesIO
import json
import re
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.schemas.analysis import AnalysisDetailResponse


def safe_export_filename(title: str | None, analysis_id: int, ext: str) -> str:
    """Create a sanitized Content-Disposition filename without path traversal characters."""
    base = (title or f"brief-{analysis_id}").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:60]
    if not slug:
        slug = f"brief-{analysis_id}"
    return f"briefready-{slug}-{analysis_id}.{ext}"


def generate_json_export(detail: AnalysisDetailResponse) -> bytes:
    """Build a documented JSON export containing request, analysis, evidence, questions, brief, and checklist."""
    payload = {
        "schema_version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "analysis_metadata": {
            "id": detail.id,
            "project_title": detail.project_title,
            "model_name": detail.model_name,
            "analysis_status": detail.analysis_status,
            "created_at": detail.created_at.isoformat(),
            "updated_at": detail.updated_at.isoformat(),
            "counts": detail.counts.model_dump(),
        },
        "original_request": detail.original_request,
        "summary": detail.summary,
        "requirements_analysis": [
            {
                "id": r.id,
                "requirement": r.requirement_text,
                "category": r.category,
                "status": r.status,
                "evidence_quote": r.evidence_quote,
                "explanation": r.explanation,
                "clarification_needed": r.clarification_needed,
            }
            for r in detail.requirements
        ],
        "ambiguous_phrases": [item.model_dump() for item in detail.ambiguous_phrases],
        "missing_decisions": [item.model_dump() for item in detail.missing_decisions],
        "client_questions": [
            {
                "id": q.id,
                "priority": q.priority,
                "question": q.question,
                "reason": q.reason,
                "related_requirement": q.related_requirement,
            }
            for q in detail.client_questions
        ],
        "deliverables_checklist": [
            {
                "id": d.id,
                "title": d.title,
                "description": d.description,
                "source_requirement": d.source_requirement,
                "is_completed": d.is_completed,
            }
            for d in detail.deliverables
        ],
        "project_brief": detail.project_brief.model_dump(),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def _brief_sections(detail: AnalysisDetailResponse) -> list[tuple[str, str | list[str]]]:
    b = detail.project_brief
    return [
        ("1. Project Overview", b.overview),
        ("2. Project Objectives", b.objectives),
        ("3. Target Users", b.target_users),
        ("4. Confirmed Scope", b.confirmed_scope),
        ("5. Functional Requirements", b.functional_requirements),
        ("6. Technical Requirements", b.technical_requirements),
        ("7. Deliverables", b.deliverables),
        ("8. Responsibilities", b.responsibilities),
        ("9. Constraints and Dependencies", b.constraints),
        ("10. Timeline", b.timeline),
        ("11. Acceptance Criteria", b.acceptance_criteria),
        ("12. Open Questions", b.open_questions),
        ("13. Items To Be Confirmed", b.to_be_confirmed),
    ]


def generate_pdf_export(detail: AnalysisDetailResponse) -> bytes:
    """Generate a professionally styled PDF report using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=detail.project_title or f"BriefReady Brief #{detail.id}",
    )

    navy = colors.HexColor("#0F2744")
    accent_blue = colors.HexColor("#2563EB")
    slate = colors.HexColor("#475569")
    border_grey = colors.HexColor("#E2E8F0")
    bg_light = colors.HexColor("#F8FAFC")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BRTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=24,
        textColor=navy,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "BRSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=slate,
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "BRH2",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=navy,
        spaceBefore=12,
        spaceAfter=6,
    )
    h3_style = ParagraphStyle(
        "BRH3",
        parent=styles["Heading3"],
        fontSize=10.5,
        leading=14,
        textColor=accent_blue,
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "BRBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )
    quote_style = ParagraphStyle(
        "BRQuote",
        parent=body_style,
        fontSize=9,
        leftIndent=12,
        textColor=slate,
        backColor=bg_light,
        borderPadding=4,
    )

    story: list = []
    title_text = escape(detail.project_title or f"Project Brief #{detail.id}")
    story.append(Paragraph(f"BriefReady | {title_text}", title_style))
    story.append(
        Paragraph(
            f"Generated {detail.created_at.strftime('%Y-%m-%d %H:%M UTC')} | "
            f"Confirmed: {detail.counts.confirmed} | "
            f"Unclear: {detail.counts.unclear} | "
            f"Missing: {detail.counts.missing}",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=border_grey, spaceAfter=10))

    # Executive Summary
    story.append(Paragraph("Executive Summary", h2_style))
    story.append(Paragraph(escape(detail.summary), body_style))

    # Editable Project Brief Sections
    story.append(Paragraph("Structured Project Brief", h2_style))
    for heading, value in _brief_sections(detail):
        story.append(Paragraph(escape(heading), h3_style))
        if isinstance(value, list):
            if not value:
                story.append(Paragraph("• To be confirmed", body_style))
            else:
                for entry in value:
                    story.append(Paragraph(f"• {escape(str(entry))}", body_style))
        else:
            story.append(Paragraph(escape(str(value or "To be confirmed")), body_style))

    # Prioritized Client Questions
    story.append(Paragraph("Prioritized Client Questions", h2_style))
    if not detail.client_questions:
        story.append(Paragraph("No open questions.", body_style))
    else:
        q_rows = [["Priority", "Question", "Why It Matters"]]
        for q in detail.client_questions:
            q_rows.append(
                [
                    Paragraph(escape(q.priority.upper()), body_style),
                    Paragraph(escape(q.question), body_style),
                    Paragraph(escape(q.reason), body_style),
                ]
            )
        q_table = Table(q_rows, colWidths=[0.85 * inch, 3.15 * inch, 3.0 * inch], repeatRows=1)
        q_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, border_grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(q_table)

    # Deliverables Checklist
    story.append(Paragraph("Confirmed Deliverables Checklist", h2_style))
    if not detail.deliverables:
        story.append(Paragraph("No confirmed deliverables extracted yet.", body_style))
    else:
        for d in detail.deliverables:
            mark = "[Done]" if d.is_completed else "[ ]"
            story.append(
                Paragraph(
                    f"<b>{mark} {escape(d.title)}</b> — {escape(d.description)}",
                    body_style,
                )
            )

    # Requirements & Evidence Audit
    story.append(Paragraph("Requirements & Evidence Audit", h2_style))
    for req in detail.requirements:
        badge = req.status.upper()
        story.append(
            Paragraph(
                f"<b>[{escape(badge)}]</b> ({escape(req.category)}) {escape(req.requirement_text)}",
                body_style,
            )
        )
        if req.evidence_quote:
            story.append(Paragraph(f"Evidence: \"{escape(req.evidence_quote)}\"", quote_style))
        story.append(Paragraph(escape(req.explanation), body_style))
        story.append(Spacer(1, 4))

    # Original Client Request
    story.append(Paragraph("Original Client Request (Verbatim)", h2_style))
    story.append(Paragraph(escape(detail.original_request).replace("\n", "<br/>"), quote_style))

    doc.build(story)
    return buffer.getvalue()


def generate_docx_export(detail: AnalysisDetailResponse) -> bytes:
    """Generate a formatted Microsoft Word DOCX project brief using python-docx."""
    doc = Document()
    navy_rgb = RGBColor(15, 39, 68)
    slate_rgb = RGBColor(71, 85, 105)

    # Configure default Normal style
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

    title_p = doc.add_heading(
        f"BriefReady | {detail.project_title or f'Project Brief #{detail.id}'}",
        level=0,
    )
    for run in title_p.runs:
        run.font.color.rgb = navy_rgb

    meta_p = doc.add_paragraph(
        f"Created: {detail.created_at.strftime('%Y-%m-%d %H:%M UTC')}  |  "
        f"Confirmed: {detail.counts.confirmed}  |  "
        f"Unclear: {detail.counts.unclear}  |  "
        f"Missing: {detail.counts.missing}"
    )
    meta_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for run in meta_p.runs:
        run.font.size = Pt(9.5)
        run.font.color.rgb = slate_rgb

    def add_section_heading(text: str) -> None:
        h = doc.add_heading(text, level=1)
        for run in h.runs:
            run.font.color.rgb = navy_rgb

    add_section_heading("Executive Summary")
    doc.add_paragraph(detail.summary)

    add_section_heading("Structured Project Brief")
    for heading, value in _brief_sections(detail):
        sh = doc.add_heading(heading, level=2)
        for run in sh.runs:
            run.font.color.rgb = RGBColor(37, 99, 235)
        if isinstance(value, list):
            if not value:
                doc.add_paragraph("To be confirmed", style="List Bullet")
            else:
                for entry in value:
                    doc.add_paragraph(str(entry), style="List Bullet")
        else:
            doc.add_paragraph(str(value or "To be confirmed"))

    add_section_heading("Prioritized Client Questions")
    if not detail.client_questions:
        doc.add_paragraph("No open questions.")
    else:
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = "Priority"
        hdr_cells[1].text = "Question"
        hdr_cells[2].text = "Why It Matters"
        for cell in hdr_cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.bold = True

        for q in detail.client_questions:
            row_cells = table.add_row().cells
            row_cells[0].text = q.priority.upper()
            row_cells[1].text = q.question
            row_cells[2].text = q.reason

    add_section_heading("Confirmed Deliverables Checklist")
    if not detail.deliverables:
        doc.add_paragraph("No confirmed deliverables extracted yet.")
    else:
        for d in detail.deliverables:
            checkbox = "[x]" if d.is_completed else "[ ]"
            p = doc.add_paragraph(style="List Bullet")
            run_title = p.add_run(f"{checkbox} {d.title}: ")
            run_title.bold = True
            p.add_run(d.description)

    add_section_heading("Requirements & Evidence Audit")
    for req in detail.requirements:
        p = doc.add_paragraph()
        tag = p.add_run(f"[{req.status.upper()} | {req.category}] ")
        tag.bold = True
        p.add_run(req.requirement_text)
        if req.evidence_quote:
            qp = doc.add_paragraph(f'Evidence: "{req.evidence_quote}"')
            qp.paragraph_format.left_indent = Inches(0.25)
            for run in qp.runs:
                run.italic = True
                run.font.color.rgb = slate_rgb
        ep = doc.add_paragraph(req.explanation)
        ep.paragraph_format.left_indent = Inches(0.25)

    add_section_heading("Original Client Request (Verbatim)")
    orig_p = doc.add_paragraph(detail.original_request)
    orig_p.paragraph_format.left_indent = Inches(0.2)

    output = BytesIO()
    doc.save(output)
    return output.getvalue()
