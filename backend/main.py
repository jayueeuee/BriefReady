"""FastAPI application entry point for BriefReady."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import analyses, auth, briefs, exports, health
from backend.core.config import get_settings
from backend.core.dependencies import get_db
from backend.core.logging_config import configure_logging
from backend.database.connection import initialize_database_from_schema

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize MySQL database and tables from schema.sql on backend startup."""
    runtime_settings = get_settings()
    if runtime_settings.app_env != "test" and get_db not in app.dependency_overrides:
        result = initialize_database_from_schema(settings=runtime_settings)
        if result["success"]:
            logger.info(result["message"])
        else:
            logger.warning("Startup database initialization skipped/failed: %s", result["message"])
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=f"{settings.app_name} API",
        version="1.0.0",
        description=(
            "Backend REST API for BriefReady — converts unstructured client project requests "
            "into evidence-backed project briefs, requirement audits, and prioritized questions."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(Exception)
    async def safe_global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred. Please try again later."},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(analyses.router)
    app.include_router(briefs.router)
    app.include_router(exports.router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=settings.debug,
    )
