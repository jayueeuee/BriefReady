"""Authentication endpoints: local registration/login, Google OAuth, and user profile."""

import logging
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.dependencies import get_current_user
from backend.core.security import (
    create_access_token,
    create_oauth_exchange_code,
    create_oauth_state_token,
    hash_password,
    verify_oauth_exchange_code,
    verify_oauth_state_token,
    verify_password,
)
from backend.database.connection import get_db
from backend.models.user import User
from backend.schemas.auth import (
    GoogleAuthUrlResponse,
    GoogleExchangeRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# In-memory set of already-redeemed OAuth exchange JTIs to guarantee single-use.
_used_exchange_jtis: set[str] = set()

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://www.googleapis.com/oauth2/v3/userinfo"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new local user with Argon2-hashed password."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        auth_provider="local",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token, expires_in = create_access_token(user.id, user.email)
    logger.info("Registered new user id=%s", user.id)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an existing user with email and password."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token, expires_in = create_access_token(user.id, user.email)
    logger.info("User logged in id=%s", user.id)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.get("/google/login", response_model=GoogleAuthUrlResponse)
def google_login(
    redirect: bool = Query(default=False, description="Set true to redirect directly to Google"),
    settings: Settings = Depends(get_settings),
):
    """Generate a Google OAuth 2.0 authorization URL with signed CSRF state."""
    if not settings.is_google_oauth_configured:
        if redirect:
            error_params = urlencode({"oauth_error": "Google OAuth is not configured on the server."})
            return RedirectResponse(url=f"{settings.frontend_base_url}/?{error_params}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Google OAuth is not configured. Set GOOGLE_CLIENT_ID and "
                "GOOGLE_CLIENT_SECRET in your .env file."
            ),
        )

    state = create_oauth_state_token(redirect_after=settings.frontend_base_url)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "select_account",
    }
    auth_url = f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"
    if redirect:
        return RedirectResponse(url=auth_url)
    return GoogleAuthUrlResponse(auth_url=auth_url, configured=True)


@router.get("/google/callback")
def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Handle Google OAuth callback, verify state, upsert user, and redirect to frontend."""
    frontend_url = settings.frontend_base_url.rstrip("/")

    if error:
        params = urlencode({"oauth_error": f"Google authentication failed: {error}"})
        return RedirectResponse(url=f"{frontend_url}/?{params}")

    if not code or not state:
        params = urlencode({"oauth_error": "Missing OAuth code or state parameter."})
        return RedirectResponse(url=f"{frontend_url}/?{params}")

    try:
        state_payload = verify_oauth_state_token(state)
        frontend_url = str(state_payload.get("redirect_after") or frontend_url).rstrip("/")
    except jwt.PyJWTError:
        params = urlencode({"oauth_error": "Invalid or expired OAuth state parameter."})
        return RedirectResponse(url=f"{frontend_url}/?{params}")

    if not settings.is_google_oauth_configured:
        params = urlencode({"oauth_error": "Google OAuth is not configured."})
        return RedirectResponse(url=f"{frontend_url}/?{params}")

    try:
        with httpx.Client(timeout=15.0) as client:
            token_resp = client.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            token_data = token_resp.json()
            google_access_token = token_data.get("access_token")
            if not google_access_token:
                raise ValueError("Missing access_token from Google")

            userinfo_resp = client.get(
                GOOGLE_USERINFO_ENDPOINT,
                headers={"Authorization": f"Bearer {google_access_token}"},
            )
            userinfo_resp.raise_for_status()
            userinfo = userinfo_resp.json()
    except Exception as exc:
        logger.warning("Google OAuth token/userinfo exchange failed: %s", type(exc).__name__)
        params = urlencode({"oauth_error": "Failed to verify account with Google."})
        return RedirectResponse(url=f"{frontend_url}/?{params}")

    google_id = userinfo.get("sub")
    email = str(userinfo.get("email", "")).strip().lower()
    email_verified = userinfo.get("email_verified", False)
    name = str(userinfo.get("name") or email.split("@")[0] or "BriefReady User").strip()[:120]

    if not google_id or not email or not email_verified:
        params = urlencode({"oauth_error": "Google account must have a verified email address."})
        return RedirectResponse(url=f"{frontend_url}/?{params}")

    user = db.scalar(select(User).where(User.google_id == google_id))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            user.google_id = google_id
            if user.auth_provider == "local":
                user.auth_provider = "both"
        else:
            user = User(
                name=name,
                email=email,
                google_id=google_id,
                password_hash=None,
                auth_provider="google",
            )
            db.add(user)
    db.commit()
    db.refresh(user)

    exchange_code = create_oauth_exchange_code(user.id, user.email)
    params = urlencode({"oauth_code": exchange_code})
    return RedirectResponse(url=f"{frontend_url}/?{params}")


@router.post("/google/exchange", response_model=TokenResponse)
def exchange_google_code(
    payload: GoogleExchangeRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Exchange a short-lived single-use OAuth redirect code for a BriefReady JWT."""
    try:
        decoded = verify_oauth_exchange_code(payload.code)
        jti = str(decoded.get("jti", ""))
        user_id = int(decoded["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google login code.",
        )

    if not jti or jti in _used_exchange_jtis:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google login code has already been used.",
        )

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )

    _used_exchange_jtis.add(jti)
    if len(_used_exchange_jtis) > 5000:
        _used_exchange_jtis.clear()

    token, expires_in = create_access_token(user.id, user.email)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the currently authenticated user's profile."""
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update the authenticated user's profile display name."""
    current_user.name = payload.name
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user)) -> MessageResponse:
    """Acknowledge logout so clients clear their session token."""
    logger.info("User logged out id=%s", current_user.id)
    return MessageResponse(message="Logged out successfully.")
