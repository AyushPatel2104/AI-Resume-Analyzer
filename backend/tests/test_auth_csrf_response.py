import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app, create_app
from app.services.csrf import CSRF_RESPONSE_HEADER, verify_csrf_token


client = TestClient(app)
_ORIGIN = "http://localhost:3000"


def test_login_returns_csrf_header_bound_to_access_jwt():
    init_db()
    email = f"csrf-login-{uuid.uuid4().hex[:8]}@example.com"
    password = "Secret123"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
        headers={"Origin": _ORIGIN},
    )

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
        headers={"Origin": _ORIGIN},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["access_token"]
    csrf = login.headers.get(CSRF_RESPONSE_HEADER)
    assert csrf
    assert verify_csrf_token(get_settings(), csrf, body["access_token"], body["user"]["id"])


def test_register_returns_csrf_header_bound_to_access_jwt():
    init_db()
    email = f"csrf-reg-{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123", "full_name": "CSRF User"},
        headers={"Origin": _ORIGIN},
    )
    assert reg.status_code == 201
    body = reg.json()
    csrf = reg.headers.get(CSRF_RESPONSE_HEADER)
    assert csrf
    assert verify_csrf_token(get_settings(), csrf, body["access_token"], body["user"]["id"])


def test_failed_login_does_not_return_csrf_header():
    init_db()
    email = f"csrf-bad-{uuid.uuid4().hex[:8]}@example.com"
    assert client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123"},
    ).status_code == 201

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPass1"},
    )
    assert bad.status_code == 401
    assert bad.headers.get(CSRF_RESPONSE_HEADER) is None


def test_csrf_issuance_exception_does_not_set_auth_cookie():
    init_db()
    email = f"csrf-exc-{uuid.uuid4().hex[:8]}@example.com"
    settings = get_settings()
    with patch("app.api.routes.auth.issue_csrf_token", side_effect=RuntimeError("csrf failed")):
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Secret123"},
        )
    assert reg.status_code == 503
    assert reg.cookies.get(settings.auth_cookie_name) is None


def test_csrf_issuance_failure_rejects_login_without_usable_session():
    init_db()
    email = f"csrf-skip-{uuid.uuid4().hex[:8]}@example.com"
    settings = get_settings()
    with patch("app.api.routes.auth.issue_csrf_token", return_value=None):
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Secret123"},
        )
        assert reg.status_code == 503
        assert reg.headers.get(CSRF_RESPONSE_HEADER) is None
        assert reg.cookies.get(settings.auth_cookie_name) is None


def test_cors_exposes_csrf_response_header():
    init_db()
    origins = get_settings().cors_origin_list
    assert origins
    origin = origins[0]
    isolated = TestClient(create_app())
    preflight = isolated.options(
        "/api/v1/auth/login",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == origin

    email = f"cors-csrf-{uuid.uuid4().hex[:8]}@example.com"
    reg = isolated.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123"},
        headers={"Origin": origin},
    )
    assert reg.status_code == 201
    exposed = reg.headers.get("access-control-expose-headers", "")
    assert CSRF_RESPONSE_HEADER.lower() in exposed.lower()
    assert reg.headers.get(CSRF_RESPONSE_HEADER)


def test_logout_still_clears_auth_cookie():
    init_db()
    isolated = TestClient(app)
    email = f"csrf-out-{uuid.uuid4().hex[:8]}@example.com"
    reg = isolated.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123"},
    )
    assert reg.status_code == 201
    settings = get_settings()
    assert reg.headers.get(CSRF_RESPONSE_HEADER)

    logout = isolated.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": _ORIGIN,
            CSRF_RESPONSE_HEADER: reg.headers.get(CSRF_RESPONSE_HEADER),
        },
    )
    assert logout.status_code == 204
    cleared = [
        h
        for h in logout.headers.get_list("set-cookie")
        if h.startswith(f"{settings.auth_cookie_name}=")
    ]
    assert cleared
    assert "max-age=0" in cleared[0].lower() or "Max-Age=0" in cleared[0]