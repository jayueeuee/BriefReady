"""Smoke tests for health endpoints and Streamlit multipage rendering."""

from pathlib import Path

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_health_endpoints(client: TestClient) -> None:
    for path in ("/health", "/api/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["app_name"] == "BriefReady"
        assert body["database"] == "connected"


def test_streamlit_multipage_navigation_and_auth_guard() -> None:
    at = AppTest.from_file(str(ROOT_DIR / "frontend" / "app.py"), default_timeout=15)
    at.run()
    assert not at.exception, f"Exception on app.py: {at.exception}"

    # Navigate to Login page
    at.switch_page("pages/1_Login.py").run()
    assert not at.exception, f"Exception on 1_Login.py: {at.exception}"

    # Navigate to Register page
    at.switch_page("pages/2_Register.py").run()
    assert not at.exception, f"Exception on 2_Register.py: {at.exception}"

    # Navigate to protected Dashboard page while logged out -> auth guard prompts login cleanly
    at.switch_page("pages/3_Dashboard.py").run()
    assert not at.exception, f"Exception on 3_Dashboard.py auth guard: {at.exception}"
    assert any("sign in" in w.value.lower() for w in at.warning)
