"""End-to-end REST API workflow tests: validation, ownership isolation, brief edits, checklist, rate limiting."""

from fastapi.testclient import TestClient
import pytest

from backend.services.hf_client import AIModelResponse, AIServiceError
from backend.tests.conftest import register_and_login


def _sample_ai_response_dict(original_request: str) -> dict:
    return {
        "project_title": "Portfolio Site",
        "original_request": original_request,
        "summary": "Portfolio website with Home and Contact pages.",
        "requirements": [
            {
                "requirement": "Portfolio website",
                "category": "deliverable",
                "status": "confirmed",
                "evidence_quote": "portfolio website",
                "explanation": "Explicitly requested.",
            },
            {
                "requirement": "Hosting provider",
                "category": "responsibility",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "Hosting is not specified.",
            },
        ],
        "ambiguous_phrases": [],
        "missing_decisions": [
            {"decision": "Hosting provider", "importance": "high", "reason": "Needed for launch"}
        ],
        "client_questions": [
            {
                "question": "Who will provide and pay for hosting?",
                "priority": "high",
                "reason": "Clarifies deployment responsibility.",
                "related_requirement": "Hosting provider",
            }
        ],
        "deliverables_checklist": [
            {
                "title": "Portfolio website build",
                "description": "Core portfolio website deliverable.",
                "source_requirement": "Portfolio website",
                "is_completed": False,
            }
        ],
        "project_brief": {
            "overview": "Portfolio website project.",
            "objectives": "To be confirmed",
            "target_users": "To be confirmed",
            "confirmed_scope": ["Portfolio website"],
            "functional_requirements": [],
            "technical_requirements": [],
            "deliverables": ["Portfolio website"],
            "responsibilities": [],
            "constraints": [],
            "timeline": "To be confirmed",
            "acceptance_criteria": [],
            "open_questions": [],
            "to_be_confirmed": [],
        },
    }


def test_empty_and_too_long_requests_rejected(client: TestClient) -> None:
    token, _ = register_and_login(client, email="val@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    empty_resp = client.post("/api/analyses", json={"original_request": "   "}, headers=headers)
    assert empty_resp.status_code == 422

    too_long = client.post(
        "/api/analyses",
        json={"original_request": "x" * 6000},
        headers=headers,
    )
    assert too_long.status_code == 422


def test_invalid_ai_json_does_not_persist_malformed_analysis(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.services.hf_client import HuggingFaceClient

    def mock_invalid(self, **kwargs):
        raise AIServiceError("Model returned invalid JSON output.", status_code=502)

    monkeypatch.setattr(HuggingFaceClient, "generate_structured_json", mock_invalid)

    token, _ = register_and_login(client, email="badai@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/api/analyses",
        json={"original_request": "Build a portfolio website."},
        headers=headers,
    )
    assert resp.status_code == 502

    # Nothing saved in database
    listed = client.get("/api/analyses", headers=headers)
    assert listed.status_code == 200
    assert listed.json() == []


def test_full_analysis_ownership_brief_edit_checklist_and_delete(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.services.hf_client import HuggingFaceClient

    req_text = "Build a portfolio website for my studio."

    def mock_ok(self, **kwargs):
        return AIModelResponse(
            raw_text="{}",
            parsed_json=_sample_ai_response_dict(req_text),
            model_name="deepseek-ai/DeepSeek-V4.1-Flash",
        )

    monkeypatch.setattr(HuggingFaceClient, "generate_structured_json", mock_ok)

    token_a, _ = register_and_login(client, email="usera@example.com")
    token_b, _ = register_and_login(client, email="userb@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates analysis
    created = client.post(
        "/api/analyses",
        json={"project_title": "Studio Site", "original_request": req_text},
        headers=headers_a,
    )
    assert created.status_code == 201, created.text
    detail = created.json()
    aid = detail["id"]
    did = detail["deliverables"][0]["id"]
    assert detail["original_request"] == req_text

    # Dashboard metrics reflect saved data
    dash = client.get("/api/analyses/dashboard", headers=headers_a)
    assert dash.status_code == 200
    assert dash.json()["total_analyses"] == 1
    assert dash.json()["total_confirmed"] == 1
    assert dash.json()["total_missing"] == 1

    # User B cannot read, edit, export, toggle deliverable, or delete User A's analysis
    assert client.get(f"/api/analyses/{aid}", headers=headers_b).status_code == 404
    assert client.get(f"/api/analyses/{aid}/brief", headers=headers_b).status_code == 404
    assert client.get(f"/api/analyses/{aid}/export/json", headers=headers_b).status_code == 404
    assert client.patch(f"/api/deliverables/{did}", json={"is_completed": True}, headers=headers_b).status_code == 404
    assert client.delete(f"/api/analyses/{aid}", headers=headers_b).status_code == 404

    # User A edits and saves brief
    updated_brief = dict(detail["project_brief"])
    updated_brief["objectives"] = "Showcase studio portfolio work cleanly."
    put_resp = client.put(
        f"/api/analyses/{aid}/brief",
        json={"brief": updated_brief},
        headers=headers_a,
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["brief"]["objectives"] == "Showcase studio portfolio work cleanly."

    # User A toggles deliverable completion
    patch_resp = client.patch(
        f"/api/deliverables/{did}",
        json={"is_completed": True},
        headers=headers_a,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_completed"] is True

    # Search filter works
    search_hit = client.get("/api/analyses", params={"search": "Studio"}, headers=headers_a)
    assert len(search_hit.json()) == 1
    search_miss = client.get("/api/analyses", params={"search": "NonexistentXYZ"}, headers=headers_a)
    assert len(search_miss.json()) == 0

    # Delete cascades cleanly
    del_resp = client.delete(f"/api/analyses/{aid}", headers=headers_a)
    assert del_resp.status_code == 200
    assert client.get(f"/api/analyses/{aid}", headers=headers_a).status_code == 404


def test_ai_rate_limiting_enforced(
    client: TestClient,
    test_settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.services.hf_client import HuggingFaceClient

    test_settings.ai_rate_limit_requests = 2

    def mock_ok(self, **kwargs):
        return AIModelResponse(
            raw_text="{}",
            parsed_json=_sample_ai_response_dict("Build a portfolio website."),
            model_name="deepseek-ai/DeepSeek-V4.1-Flash",
        )

    monkeypatch.setattr(HuggingFaceClient, "generate_structured_json", mock_ok)

    token, _ = register_and_login(client, email="ratelimit@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    for _ in range(2):
        r = client.post("/api/analyses", json={"original_request": "Build a portfolio website."}, headers=headers)
        assert r.status_code == 201

    limited = client.post("/api/analyses", json={"original_request": "Build a portfolio website."}, headers=headers)
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
