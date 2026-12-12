"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Centralized configuration for BriefReady backend."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "BriefReady"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Server
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    backend_base_url: str = "http://127.0.0.1:8000"
    frontend_base_url: str = "http://localhost:8501"
    cors_origins: str = "http://localhost:8501,http://127.0.0.1:8501"

    # Database
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "briefready_user"
    mysql_password: str = ""
    mysql_database: str = "briefready"
    database_url: str = ""
    mysql_ssl: bool = False
    mysql_ssl_ca: str = ""
    sql_file: str = "schema.sql"

    # JWT & Security
    jwt_secret_key: str = Field(
        default="dev-insecure-secret-change-in-production-32chars",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://127.0.0.1:8000/api/auth/google/callback"

    # Hugging Face / OpenRouter / Groq Inference Providers
    hf_api_token: str = ""
    openrouter_api_key: str = ""
    groq_api_key: str = ""
    hf_api_base_url: str = "https://router.huggingface.co/v1"
    hf_primary_model: str = "deepseek-ai/DeepSeek-V4.1-Flash"
    hf_fallback_model: str = "Qwen/Qwen3.6-27B"
    hf_request_timeout_seconds: int = 90
    hf_max_retries: int = 2
    hf_temperature: float = 0.1

    # Rate Limiting & Input Validation
    ai_rate_limit_requests: int = 15
    ai_rate_limit_window_seconds: int = 60
    max_request_chars: int = 25000

    @property
    def effective_database_url(self) -> str:
        """Return explicit DATABASE_URL or construct a MySQL+PyMySQL URL."""
        if self.database_url.strip():
            return self.database_url.strip()
        return URL.create(
            "mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4"},
        ).render_as_string(hide_password=False)

    def validate_database_configuration(self) -> None:
        """Raise a clear error before connecting when required MySQL settings are absent."""
        if self.database_url.strip():
            return

        missing = []
        if not self.mysql_host.strip():
            missing.append("MYSQL_HOST")
        if not self.mysql_user.strip():
            missing.append("MYSQL_USER")
        if not self.mysql_password.strip():
            missing.append("MYSQL_PASSWORD")
        if not self.mysql_database.strip():
            missing.append("MYSQL_DATABASE")
        if self.mysql_port < 1:
            missing.append("MYSQL_PORT")
        if missing:
            names = ", ".join(missing)
            raise ValueError(
                f"Missing required database setting(s): {names}. "
                f"Check the project-root .env file: {ENV_FILE}"
            )

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_google_oauth_configured(self) -> bool:
        """Return True if Google OAuth credentials look configured."""
        return bool(
            self.google_client_id
            and self.google_client_secret
            and "your_google_oauth" not in self.google_client_id
            and "your_google_oauth" not in self.google_client_secret
        )

    @property
    def ai_provider_info(self) -> tuple[str, str]:
        """Return (provider_display_name, expected_env_var) for the configured AI base URL."""
        base = self.hf_api_base_url.lower()
        if "groq.com" in base:
            return "Groq", "GROQ_API_KEY"
        if "openrouter.ai" in base:
            return "OpenRouter", "OPENROUTER_API_KEY"
        if "huggingface.co" in base:
            return "Hugging Face", "HF_API_TOKEN"
        return "AI Provider", "GROQ_API_KEY / OPENROUTER_API_KEY / HF_API_TOKEN"

    @property
    def effective_ai_api_key(self) -> str:
        """Return the API key matching the active AI base URL."""
        base = self.hf_api_base_url.lower()
        if "groq.com" in base:
            return self.groq_api_key.strip()
        if "openrouter.ai" in base:
            return self.openrouter_api_key.strip()
        if "huggingface.co" in base:
            return self.hf_api_token.strip()
        return (
            self.groq_api_key.strip()
            or self.openrouter_api_key.strip()
            or self.hf_api_token.strip()
        )

    @property
    def is_hf_configured(self) -> bool:
        """Return True if an AI inference token/key looks configured."""
        key = self.effective_ai_api_key
        return bool(key and "replace_with" not in key)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
