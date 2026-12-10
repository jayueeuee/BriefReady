"""Authentication, JWT, Argon2, and Google OAuth security tests."""

from fastapi.testclient import TestClient

from backend.core.security import (
    create_oauth_exchange_code,
    create_oauth_state_token,
    hash_password,
    verify_oauth_state_token,
    verify_password,
)
from backend.tests.conftest import register_and_login


def test_password_hashing_and_verification() -> None:
    raw = "MySecretPass!99"
    hashed = hash_password(raw)
    assert hashed != raw
    assert hashed.startswith("$argon2")
    assert verify_password(raw, hashed) is True
    assert verify_password("wrong-pass", hashed) is False
    assert verify_password(raw, None) is False


def test_register_login_profile_and_logout(client: TestClient) -> None:
    token, user = register_and_login(client, name="Alice Dev", email="alice@example.com")
    assert user["email"] == "alice@example.com"
    assert user["auth_provider"] == "local"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"name": "Alice 2", "email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Incorrect!"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["access_token"]

    # /me endpoint requires auth and returns user
    me_unauth = client.get("/api/auth/me")
    assert me_unauth.status_code == 401

    headers = {"Authorization": f"Bearer {token}"}
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Alice Dev"

    # Update display name
    upd = client.put("/api/auth/me", json={"name": "Alice Updated"}, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["name"] == "Alice Updated"

    # Logout
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200


def test_google_oauth_state_and_single_use_exchange(client: TestClient) -> None:
    state = create_oauth_state_token("http://localhost:8501")
    decoded = verify_oauth_state_token(state)
    assert decoded["purpose"] == "google_oauth_state"

    # Invalid callback state redirects with error
    bad_cb = client.get(
        "/api/auth/google/callback",
        params={"code": "abc", "state": "tampered.state.token"},
        follow_redirects=False,
    )
    assert bad_cb.status_code in (302, 307)
    assert "oauth_error=" in bad_cb.headers["location"]

    # Single-use exchange code
    _, user = register_and_login(client, email="oauth@example.com")
    exchange_code = create_oauth_exchange_code(user["id"], user["email"])

    first = client.post("/api/auth/google/exchange", json={"code": exchange_code})
    assert first.status_code == 200
    assert first.json()["access_token"]

    second = client.post("/api/auth/google/exchange", json={"code": exchange_code})
    assert second.status_code == 401
