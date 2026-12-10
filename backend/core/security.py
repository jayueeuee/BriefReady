"""Security utilities: Argon2 password hashing and JWT token handling."""

from datetime import datetime, timedelta, timezone
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
import jwt

from backend.core.config import get_settings

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plain-text password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """Verify a plain-text password against a stored Argon2 hash."""
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: int, email: str) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    settings = get_settings()
    expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an access JWT. Raises jwt.PyJWTError on failure."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != "access" or not payload.get("sub"):
        raise jwt.InvalidTokenError("Invalid token type or subject")
    return payload


def create_oauth_state_token(redirect_after: str | None = None) -> str:
    """Create a short-lived signed OAuth state token for CSRF protection."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "purpose": "google_oauth_state",
        "nonce": secrets.token_urlsafe(16),
        "redirect_after": redirect_after or settings.frontend_base_url,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_oauth_state_token(state: str) -> dict[str, Any]:
    """Validate a signed OAuth state token. Raises jwt.PyJWTError on failure."""
    settings = get_settings()
    payload = jwt.decode(
        state,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("purpose") != "google_oauth_state":
        raise jwt.InvalidTokenError("Invalid OAuth state purpose")
    return payload


def create_oauth_exchange_code(user_id: int, email: str) -> str:
    """Create a short-lived (60s) signed code so JWTs are never exposed in redirect URLs."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "purpose": "google_oauth_exchange",
        "sub": str(user_id),
        "email": email,
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=90)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_oauth_exchange_code(code: str) -> dict[str, Any]:
    """Validate the short-lived Google OAuth exchange code."""
    settings = get_settings()
    payload = jwt.decode(
        code,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("purpose") != "google_oauth_exchange" or not payload.get("sub"):
        raise jwt.InvalidTokenError("Invalid OAuth exchange code")
    return payload
