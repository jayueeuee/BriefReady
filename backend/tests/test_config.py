from pathlib import Path

import pytest

from backend.core.config import ENV_FILE, Settings


def test_settings_load_environment_from_project_root() -> None:
    project_root = Path(__file__).resolve().parents[2]
    assert ENV_FILE == project_root / ".env"
    assert Path(Settings.model_config["env_file"]) == ENV_FILE
    assert ENV_FILE.is_absolute()


def test_missing_mysql_password_reports_project_env_file() -> None:
    settings = Settings(_env_file=None, database_url="", mysql_password="")

    with pytest.raises(ValueError, match=r"MYSQL_PASSWORD.*project-root \.env"):
        settings.validate_database_configuration()


def test_effective_ai_api_key_matches_configured_provider() -> None:
    groq_settings = Settings(
        _env_file=None,
        hf_api_base_url="https://api.groq.com/openai/v1",
        groq_api_key="gsk_test_123",
        hf_api_token="hf_unrelated",
    )
    assert groq_settings.effective_ai_api_key == "gsk_test_123"
    assert groq_settings.ai_provider_info == ("Groq", "GROQ_API_KEY")

    groq_missing_key = Settings(
        _env_file=None,
        hf_api_base_url="https://api.groq.com/openai/v1",
        groq_api_key="",
        hf_api_token="hf_unrelated",
    )
    assert groq_missing_key.effective_ai_api_key == ""
    assert groq_missing_key.is_hf_configured is False
