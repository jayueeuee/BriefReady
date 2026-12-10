"""PDF, DOCX, and JSON export endpoints."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.core.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.user import User
from backend.services.analysis_service import get_analysis_with_relations, to_analysis_detail
from backend.services.export_service import (
    generate_docx_export,
    generate_json_export,
    generate_pdf_export,
    safe_export_filename,
)

router = APIRouter(prefix="/api/analyses", tags=["Exports"])


@router.get("/{analysis_id}/export/pdf")
def export_pdf(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export an owned analysis and project brief as a formatted PDF."""
    analysis = get_analysis_with_relations(analysis_id, current_user, db)
    detail = to_analysis_detail(analysis)
    pdf_bytes = generate_pdf_export(detail)
    filename = safe_export_filename(detail.project_title, detail.id, "pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{analysis_id}/export/docx")
def export_docx(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export an owned analysis and project brief as a formatted Microsoft Word DOCX."""
    analysis = get_analysis_with_relations(analysis_id, current_user, db)
    detail = to_analysis_detail(analysis)
    docx_bytes = generate_docx_export(detail)
    filename = safe_export_filename(detail.project_title, detail.id, "docx")
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{analysis_id}/export/json")
def export_json(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export an owned analysis in documented structured JSON format."""
    analysis = get_analysis_with_relations(analysis_id, current_user, db)
    detail = to_analysis_detail(analysis)
    json_bytes = generate_json_export(detail)
    filename = safe_export_filename(detail.project_title, detail.id, "json")
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
