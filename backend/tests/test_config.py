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
