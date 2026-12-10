"""Health check endpoints for BriefReady API and database status."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.database.connection import check_db_connection, get_db

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    database: str
    ai_configured: bool
    google_oauth_configured: bool
    timestamp: str


@router.get("/health", response_model=HealthResponse)
@router.get("/api/health", response_model=HealthResponse)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service health, database connectivity, and integration readiness."""
    db_ok, db_state = check_db_connection(db)
    overall_status = "ok" if db_ok else "degraded"
    return HealthResponse(
        status=overall_status,
        app_name=settings.app_name,
        environment=settings.app_env,
        database=db_state,
        ai_configured=settings.is_hf_configured,
        google_oauth_configured=settings.is_google_oauth_configured,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
