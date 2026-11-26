import re
import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.database import init_db
from app.main import app, create_app
from app.services.csrf import CSRF_RESPONSE_HEADER

_TRUSTED_ORIGIN = "http://localhost:3000"


@pytest.fixture
def auth_client() -> TestClient:
    return TestClient(app)

_POSTGRES_URL = "postgresql+psycopg2://app_user:secret@db.example.com:5432/resume_analyzer?sslmode=require"
_PRODUCTION_KWARGS = dict(
    debug=False,
    jwt_secret_key="x" * 32,
    cors_origins="https://app.example.com",
    database_url=_POSTGRES_URL,
)


def _set_cookie_headers(response) -> list[str]:
    if hasattr(response.headers, "get_list"):
        return response.headers.get_list("set-cookie")
    raw = response.headers.get("set-cookie")
    return [raw] if raw else []


def _find_auth_set_cookie(response, cookie_name: str) -> str | None:
    prefix = f"{cookie_name}="
    for header in _set_cookie_headers(response):
        if header.startswith(prefix):
            return header
    return None


def _register(
    auth_client: TestClient,
    email: str | None = None,
    password: str = "Secret123",
    full_name: str = "Test User",
):
    email = email or f"cookie-{uuid.uuid4().hex[:8]}@example.com"
    return auth_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )


def test_register_sets_httponly_cookie_matching_json_token(auth_client: TestClient):
    init_db()
    response = _register(auth_client)
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"]

    settings = get_settings()
    cookie_header = _find_auth_set_cookie(response, settings.auth_cookie_name)
    assert cookie_header is not None
    assert body["access_token"] in cookie_header or response.cookies.get(settings.auth_cookie_name) == body["access_token"]
    stored = response.cookies.get(settings.auth_cookie_name)
    assert stored == body["access_token"]

    lowered = cookie_header.lower()
    assert "httponly" in lowered
    assert f"path={settings.auth_cookie_path.lower()}" in lowered.replace(" ", "")
    assert f"samesite={settings.auth_cookie_samesite}" in lowered
    max_age = settings.auth_cookie_max_age_seconds
    assert re.search(rf"max-age={max_age}\b", cookie_header, re.IGNORECASE)

    if settings.auth_cookie_secure_resolved:
        assert "secure" in lowered
    else:
        assert "secure" not in lowered


def test_register_cookie_authenticates_me_without_bearer():
    init_db()
    isolated = TestClient(app)
    email = f"me-cookie-{uuid.uuid4().hex[:8]}@example.com"
    response = isolated.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123", "full_name": "Cookie User"},
    )
    assert response.status_code == 201
    me = isolated.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email


def test_login_sets_httponly_cookie_matching_json_token(auth_client: TestClient):
    init_db()
    email = f"login-cookie-{uuid.uuid4().hex[:8]}@example.com"
    assert _register(auth_client, email=email).status_code == 201

    settings = get_settings()
    isolated = TestClient(app)
    login = isolated.post("/api/v1/auth/login", json={"email": email, "password": "Secret123"})
    assert login.status_code == 200
    body = login.json()
    assert body["access_token"]
    cookie_header = _find_auth_set_cookie(login, settings.auth_cookie_name)
    assert cookie_header is not None
    assert login.cookies.get(settings.auth_cookie_name) == body["access_token"]
    assert "httponly" in cookie_header.lower()


def test_invalid_login_does_not_set_auth_cookie(auth_client: TestClient):
    init_db()
    email = f"nocookie-{uuid.uuid4().hex[:8]}@example.com"
    assert _register(auth_client, email=email).status_code == 201

    settings = get_settings()
    bad = auth_client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPass1"})
    assert bad.status_code == 401
    assert _find_auth_set_cookie(bad, settings.auth_cookie_name) is None


def test_logout_clears_cookie_and_returns_204(auth_client: TestClient):
    init_db()
    reg = _register(auth_client)
    assert reg.status_code == 201
    settings = get_settings()

    csrf = reg.headers.get(CSRF_RESPONSE_HEADER)
    assert csrf
    logout = auth_client.post(
        "/api/v1/auth/logout",
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    assert logout.status_code == 204
    cleared = _find_auth_set_cookie(logout, settings.auth_cookie_name)
    assert cleared is not None
    lowered = cleared.lower()
    assert settings.auth_cookie_name in cleared
    assert f"path={settings.auth_cookie_path.lower()}" in lowered.replace(" ", "")
    assert re.search(r"max-age=0\b", cleared, re.IGNORECASE) or "max-age=0" in lowered
    assert "httponly" in lowered


def test_logout_clears_cookie_without_bearer_token(auth_client: TestClient):
    init_db()
    response = auth_client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    settings = get_settings()
    cleared = _find_auth_set_cookie(response, settings.auth_cookie_name)
    assert cleared is not None


def test_development_cookie_defaults_allow_http():
    s = Settings(_env_file=None, debug=True)
    assert s.auth_cookie_httponly is True
    assert s.auth_cookie_secure_resolved is False
    assert s.auth_cookie_samesite == "lax"
    assert s.auth_cookie_path == "/"
    assert s.auth_cookie_domain is None
    assert s.auth_cookie_max_age_seconds == s.jwt_access_token_expire_minutes * 60


def test_production_rejects_disabled_httponly():
    with pytest.raises(ValidationError) as exc:
        Settings(**_PRODUCTION_KWARGS, auth_cookie_httponly=False)
    assert "AUTH_COOKIE_HTTPONLY" in str(exc.value)


def test_production_rejects_insecure_secure_flag():
    with pytest.raises(ValidationError) as exc:
        Settings(**_PRODUCTION_KWARGS, auth_cookie_secure=False)
    assert "AUTH_COOKIE_SECURE" in str(exc.value)


def test_production_rejects_invalid_samesite():
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, debug=True, auth_cookie_samesite="invalid-value")
    assert "AUTH_COOKIE_SAMESITE" in str(exc.value)


def test_production_rejects_wildcard_cookie_domain():
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, debug=True, auth_cookie_domain="*.example.com")
    assert "AUTH_COOKIE_DOMAIN" in str(exc.value)


def test_production_accepts_secure_cookie_configuration():
    s = Settings(**_PRODUCTION_KWARGS, auth_cookie_samesite="none", auth_cookie_secure=True)
    assert s.auth_cookie_secure_resolved is True
    assert s.auth_cookie_samesite == "none"


def test_auth_cookie_custom_name_via_settings(monkeypatch):
    init_db()
    monkeypatch.setenv("AUTH_COOKIE_NAME", "session_token")
    get_settings.cache_clear()
    try:
        isolated = TestClient(create_app())
        response = isolated.post(
            "/api/v1/auth/register",
            json={
                "email": f"custom-{uuid.uuid4().hex[:8]}@example.com",
                "password": "Secret123",
            },
        )
        assert response.status_code == 201
        assert _find_auth_set_cookie(response, "session_token") is not None
        assert response.cookies.get("session_token") == response.json()["access_token"]
    finally:
        monkeypatch.delenv("AUTH_COOKIE_NAME", raising=False)
        get_settings.cache_clear()


def test_bearer_authentication_still_works_after_register(auth_client: TestClient):
    init_db()
    reg = _register(auth_client)
    token = reg.json()["access_token"]
    me = auth_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == reg.json()["user"]["email"]