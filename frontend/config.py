"""Frontend configuration for Streamlit UI."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
load_dotenv(ENV_FILE, override=False)

APP_NAME = os.getenv("APP_NAME", "BriefReady")
BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
MAX_REQUEST_CHARS = int(os.getenv("MAX_REQUEST_CHARS", "25000"))
REQUEST_TIMEOUT_SECONDS = int(os.getenv("HF_REQUEST_TIMEOUT_SECONDS", "90")) + 30
