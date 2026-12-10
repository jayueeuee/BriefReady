"""Pytest fixtures for isolated database and FastAPI TestClient testing."""

from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.core.config import Settings, get_settings
from backend.core.rate_limit import ai_rate_limiter
from backend.database.base import Base
from backend.database.connection import get_db
from backend.main import create_app
import backend.models  # noqa: F401


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        hf_api_token="hf_test_dummy_token_123456",
        hf_primary_model="deepseek-ai/DeepSeek-V4.1-Flash",
        hf_fallback_model="Qwen/Qwen3.6-27B",
        hf_max_retries=1,
        max_request_chars=5000,
        ai_rate_limit_requests=10,
        ai_rate_limit_window_seconds=60,
    )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    ai_rate_limiter.reset()
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    ai_rate_limiter.reset()


def register_and_login(
    client: TestClient,
    *,
    name: str = "Test Freelancer",
    email: str = "freelancer@example.com",
    password: str = "StrongPass123!",
) -> tuple[str, dict]:
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data["user"]
