"""Tests for frontend HTTP client response handling."""

import requests
import pytest

from frontend.services import api_client
from frontend.services.api_client import APIError, BriefReadyAPIClient


def test_non_json_success_response_raises_actionable_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    response = requests.Response()
    response.status_code = 200
    response.headers["Content-Type"] = "text/html"
    response._content = b"<html>not the API</html>"
    monkeypatch.setattr(api_client.requests, "request", lambda **_kwargs: response)

    with pytest.raises(APIError, match="non-JSON response") as error:
        BriefReadyAPIClient(base_url="http://backend.test").get_google_auth_url()

    assert error.value.status_code == 502
    assert "HTTP 200" in error.value.message
    assert "text/html" in error.value.message
    assert "BACKEND_BASE_URL" in error.value.message
