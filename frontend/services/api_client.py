"""HTTP client communicating exclusively with the FastAPI backend."""

from typing import Any

import requests

from frontend.config import BACKEND_BASE_URL, REQUEST_TIMEOUT_SECONDS


class APIError(Exception):
    """Structured error raised when the FastAPI backend returns an error."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _extract_error_message(response: requests.Response) -> str:
    try:
        data = response.json()
        detail = data.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, list) and detail:
            return "; ".join(str(item.get("msg", item)) for item in detail)
    except Exception:
        pass
    return f"Request failed with status {response.status_code}."


class BriefReadyAPIClient:
    """Thin REST client wrapper for BriefReady backend endpoints."""

    def __init__(self, access_token: str | None = None, base_url: str = BACKEND_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")
        self.access_token = access_token

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: int = 35,
        expect_bytes: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        try:
            resp = requests.request(
                method=method,
                url=url,
                headers=self._headers(),
                json=json,
                params=params,
                timeout=timeout,
            )
        except requests.Timeout as exc:
            raise APIError("The server took too long to respond. Please try again.", 504) from exc
        except requests.ConnectionError as exc:
            raise APIError(
                "Unable to connect to the BriefReady backend server. Make sure FastAPI is running.",
                503,
            ) from exc
        except requests.RequestException as exc:
            raise APIError(f"Network error: {exc}", 502) from exc

        if not resp.ok:
            raise APIError(_extract_error_message(resp), resp.status_code)

        if expect_bytes:
            return resp.content
        if not resp.content:
            return {}
        try:
            return resp.json()
        except requests.exceptions.JSONDecodeError as exc:
            content_type = resp.headers.get("Content-Type", "unknown")
            raise APIError(
                "The backend returned a non-JSON response "
                f"(HTTP {resp.status_code}, content type {content_type}). "
                "Check that BACKEND_BASE_URL points to the FastAPI server.",
                502,
            ) from exc

    # --- Health ---
    def health(self) -> dict[str, Any]:
        return self._request("GET", "/api/health", timeout=20)

    # --- Auth ---
    def register(self, name: str, email: str, password: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/auth/register",
            json={"name": name, "email": email, "password": password},
        )

    def login(self, email: str, password: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def get_google_auth_url(self) -> dict[str, Any]:
        return self._request("GET", "/api/auth/google/login", timeout=5)

    def exchange_google_code(self, code: str) -> dict[str, Any]:
        return self._request("POST", "/api/auth/google/exchange", json={"code": code})

    def get_me(self) -> dict[str, Any]:
        return self._request("GET", "/api/auth/me")

    def update_me(self, name: str) -> dict[str, Any]:
        return self._request("PUT", "/api/auth/me", json={"name": name})

    def logout(self) -> dict[str, Any]:
        return self._request("POST", "/api/auth/logout")

    # --- Analyses ---
    def get_dashboard_stats(self) -> dict[str, Any]:
        return self._request("GET", "/api/analyses/dashboard")

    def create_analysis(self, original_request: str, project_title: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"original_request": original_request}
        if project_title and project_title.strip():
            payload["project_title"] = project_title.strip()
        return self._request(
            "POST",
            "/api/analyses",
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    def list_analyses(
        self,
        search: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if search and search.strip():
            params["search"] = search.strip()
        if status and status != "all":
            params["status"] = status
        return self._request("GET", "/api/analyses", params=params)

    def get_analysis(self, analysis_id: int) -> dict[str, Any]:
        return self._request("GET", f"/api/analyses/{analysis_id}")

    def delete_analysis(self, analysis_id: int) -> dict[str, Any]:
        return self._request("DELETE", f"/api/analyses/{analysis_id}")

    # --- Brief & Checklist ---
    def get_brief(self, analysis_id: int) -> dict[str, Any]:
        return self._request("GET", f"/api/analyses/{analysis_id}/brief")

    def update_brief(self, analysis_id: int, brief_data: dict[str, Any]) -> dict[str, Any]:
        return self._request(
            "PUT",
            f"/api/analyses/{analysis_id}/brief",
            json={"brief": brief_data},
        )

    def toggle_deliverable(self, deliverable_id: int, is_completed: bool) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/api/deliverables/{deliverable_id}",
            json={"is_completed": is_completed},
        )

    # --- Exports ---
    def download_export(self, analysis_id: int, fmt: str) -> bytes:
        return self._request(
            "GET",
            f"/api/analyses/{analysis_id}/export/{fmt}",
            expect_bytes=True,
            timeout=30,
        )
