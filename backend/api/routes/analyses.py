"""Analysis CRUD, dashboard statistics, and AI execution endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import enforce_ai_rate_limit
from backend.database.connection import get_db
from backend.models.user import User
from backend.schemas.analysis import (
    AnalysisDetailResponse,
    AnalysisSummaryResponse,
    CreateAnalysisRequest,
    DashboardStatsResponse,
)
from backend.schemas.auth import MessageResponse
from backend.services.analysis_service import (
    create_and_save_analysis,
    delete_user_analysis,
    get_analysis_with_relations,
    get_dashboard_stats,
    list_user_analyses,
    to_analysis_detail,
    to_analysis_summary,
)
from backend.services.hf_client import AIServiceError

router = APIRouter(prefix="/api/analyses", tags=["Analyses"])


@router.get("/dashboard", response_model=DashboardStatsResponse)
def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Return aggregate requirement metrics and recent analyses for the authenticated user."""
    return get_dashboard_stats(current_user, db)


@router.post("", response_model=AnalysisDetailResponse, status_code=status.HTTP_201_CREATED)
def create_analysis(
    payload: CreateAnalysisRequest,
    _: None = Depends(enforce_ai_rate_limit),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalysisDetailResponse:
    """Analyze a new client project request with AI and persist the structured results."""
    try:
        analysis = create_and_save_analysis(payload, current_user, db, settings=settings)
        return to_analysis_detail(analysis)
    except AIServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("", response_model=list[AnalysisSummaryResponse])
def list_analyses(
    search: str | None = Query(default=None, max_length=200),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisSummaryResponse]:
    """List the authenticated user's analyses with optional search and status filters."""
    analyses = list_user_analyses(current_user, db, search=search, status_filter=status_filter)
    return [to_analysis_summary(a) for a in analyses]


@router.get("/{analysis_id}", response_model=AnalysisDetailResponse)
def get_analysis(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisDetailResponse:
    """Return full details of a single owned analysis."""
    analysis = get_analysis_with_relations(analysis_id, current_user, db)
    return to_analysis_detail(analysis)


@router.delete("/{analysis_id}", response_model=MessageResponse)
def delete_analysis(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete an owned analysis and all related records."""
    delete_user_analysis(analysis_id, current_user, db)
    return MessageResponse(message="Analysis deleted successfully.")
