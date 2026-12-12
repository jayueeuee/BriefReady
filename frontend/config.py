"""Frontend configuration for Streamlit UI."""

import os
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
load_dotenv(ENV_FILE, override=False)


def _get_config(key: str, default: str) -> str:
    """Read a config value from environment variables, falling back to Streamlit secrets."""
    env_val = os.getenv(key)
    if env_val is not None and str(env_val).strip():
        return str(env_val).strip()
    try:
        if key in st.secrets:
            val = st.secrets[key]
            if val is not None and str(val).strip():
                return str(val).strip()
    except Exception:
        pass
    return default


APP_NAME = _get_config("APP_NAME", "BriefReady")
BACKEND_BASE_URL = _get_config("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
MAX_REQUEST_CHARS = int(_get_config("MAX_REQUEST_CHARS", "25000"))
REQUEST_TIMEOUT_SECONDS = int(_get_config("HF_REQUEST_TIMEOUT_SECONDS", "90")) + 30
