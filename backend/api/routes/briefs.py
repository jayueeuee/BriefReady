"""Project brief and deliverables checklist endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.user import User
from backend.schemas.brief import (
    DeliverableResponse,
    DeliverableUpdateRequest,
    ProjectBriefResponse,
    ProjectBriefSchema,
    ProjectBriefUpdateRequest,
)
from backend.services.brief_service import (
    get_brief_for_analysis,
    get_checklist_for_analysis,
    toggle_deliverable_completion,
    update_brief_for_analysis,
)

router = APIRouter(tags=["Briefs & Checklist"])


@router.get("/api/analyses/{analysis_id}/brief", response_model=ProjectBriefResponse)
def get_brief(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectBriefResponse:
    """Retrieve the editable project brief for an owned analysis."""
    brief = get_brief_for_analysis(analysis_id, current_user, db)
    return ProjectBriefResponse(
        id=brief.id,
        analysis_id=brief.analysis_id,
        brief=ProjectBriefSchema.model_validate(brief.brief_json),
        edited_at=brief.edited_at,
    )


@router.put("/api/analyses/{analysis_id}/brief", response_model=ProjectBriefResponse)
def update_brief(
    analysis_id: int,
    payload: ProjectBriefUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectBriefResponse:
    """Save edits to an owned project brief."""
    brief = update_brief_for_analysis(analysis_id, payload.brief, current_user, db)
    return ProjectBriefResponse(
        id=brief.id,
        analysis_id=brief.analysis_id,
        brief=ProjectBriefSchema.model_validate(brief.brief_json),
        edited_at=brief.edited_at,
    )


@router.get("/api/analyses/{analysis_id}/checklist", response_model=list[DeliverableResponse])
def get_checklist(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DeliverableResponse]:
    """Retrieve the confirmed deliverables checklist for an owned analysis."""
    items = get_checklist_for_analysis(analysis_id, current_user, db)
    return [DeliverableResponse.model_validate(item) for item in items]


@router.patch("/api/deliverables/{deliverable_id}", response_model=DeliverableResponse)
def update_deliverable(
    deliverable_id: int,
    payload: DeliverableUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeliverableResponse:
    """Update completion status of a deliverable belonging to the current user."""
    updated = toggle_deliverable_completion(deliverable_id, payload.is_completed, current_user, db)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deliverable not found.",
        )
    return DeliverableResponse.model_validate(updated)
