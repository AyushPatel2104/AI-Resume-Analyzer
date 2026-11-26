import uuid

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app, create_app


def _register(client: TestClient, email: str | None = None) -> dict:
    email = email or f"deps-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123", "full_name": "Deps Test"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_cookie_only_default_name_authenticates_me():
    init_db()
    client = TestClient(app)
    body = _register(client)
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == body["user"]["email"]


def test_bearer_only_without_cookie_still_works():
    init_db()
    register = TestClient(app)
    body = _register(register)
    token = body["access_token"]

    bare = TestClient(app)
    me = bare.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == body["user"]["email"]


def test_mismatched_bearer_and_cookie_returns_401():
    init_db()
    client_a = TestClient(app)
    body_a = _register(client_a, email=f"a-{uuid.uuid4().hex[:8]}@example.com")
    token_a = body_a["access_token"]

    client_b = TestClient(app)
    body_b = _register(client_b, email=f"b-{uuid.uuid4().hex[:8]}@example.com")
    assert client_b.cookies.get(get_settings().auth_cookie_name)

    me = client_b.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_a}"})
    assert me.status_code == 401
    assert me.json()["detail"] == "Session credentials mismatch."


def test_invalid_bearer_falls_back_to_valid_cookie_on_me():
    init_db()
    client = TestClient(app)
    body = _register(client)
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == body["user"]["email"]


def test_invalid_cookie_returns_401():
    init_db()
    client = TestClient(app)
    settings = get_settings()
    client.cookies.set(settings.auth_cookie_name, "not-a-valid-jwt")
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 401


def test_custom_cookie_name_cookie_only_me(monkeypatch):
    init_db()
    monkeypatch.setenv("AUTH_COOKIE_NAME", "session_token")
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        email = f"custom-deps-{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Secret123"},
        )
        assert reg.status_code == 201
        assert client.cookies.get("session_token") == reg.json()["access_token"]
        assert client.cookies.get("access_token") is None

        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == email
    finally:
        monkeypatch.delenv("AUTH_COOKIE_NAME", raising=False)
        get_settings.cache_clear()