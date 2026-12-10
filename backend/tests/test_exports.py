"""Tests for PDF, DOCX, and JSON export endpoints and Alembic migrations."""

from io import BytesIO
import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from docx import Document
from fastapi.testclient import TestClient
import pytest

from backend.services.hf_client import AIModelResponse
from backend.tests.conftest import register_and_login
from backend.tests.test_api_workflow import _sample_ai_response_dict


def test_pdf_docx_and_json_exports(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.services.hf_client import HuggingFaceClient

    req_text = "Build a portfolio website with <special> & characters."

    def mock_ok(self, **kwargs):
        return AIModelResponse(
            raw_text="{}",
            parsed_json=_sample_ai_response_dict(req_text),
            model_name="deepseek-ai/DeepSeek-V4.1-Flash",
        )

    monkeypatch.setattr(HuggingFaceClient, "generate_structured_json", mock_ok)

    token, _ = register_and_login(client, email="exporter@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/analyses",
        json={"project_title": "Export Test & Brief", "original_request": req_text},
        headers=headers,
    )
    assert created.status_code == 201
    aid = created.json()["id"]

    # PDF Export
    pdf_resp = client.get(f"/api/analyses/{aid}/export/pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 500

    # DOCX Export
    docx_resp = client.get(f"/api/analyses/{aid}/export/docx", headers=headers)
    assert docx_resp.status_code == 200
    assert "wordprocessingml" in docx_resp.headers["content-type"]
    parsed_doc = Document(BytesIO(docx_resp.content))
    full_text = "\n".join(p.text for p in parsed_doc.paragraphs)
    assert "Export Test & Brief" in full_text
    assert req_text in full_text

    # JSON Export
    json_resp = client.get(f"/api/analyses/{aid}/export/json", headers=headers)
    assert json_resp.status_code == 200
    exported = json.loads(json_resp.content.decode("utf-8"))
    assert exported["schema_version"] == "1.0"
    assert exported["original_request"] == req_text
    assert "requirements_analysis" in exported
    assert "client_questions" in exported
    assert "deliverables_checklist" in exported
    assert "project_brief" in exported


def test_alembic_migrations_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "migration_check.sqlite"
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "head")
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")
