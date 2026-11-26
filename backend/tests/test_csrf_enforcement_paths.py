import uuid

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app
from app.services.csrf import CSRF_RESPONSE_HEADER

_TRUSTED_ORIGIN = "http://localhost:3000"


def _register(client: TestClient) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": f"path-{uuid.uuid4().hex[:8]}@example.com", "password": "Secret123"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert reg.status_code == 201
    csrf = reg.headers.get(CSRF_RESPONSE_HEADER)
    assert csrf
    return csrf


def test_put_requires_csrf_with_cookie():
    init_db()
    client = TestClient(app)
    csrf = _register(client)
    created = client.post(
        "/api/v1/jobs",
        json={
            "title": "To Patch",
            "company_name": "Co",
            "job_description": "Description long enough for validation rules.",
        },
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    assert created.status_code == 201
    job_id = created.json()["id"]

    denied = client.put(
        f"/api/v1/jobs/{job_id}",
        json={"title": "Updated"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert denied.status_code == 403

    allowed = client.put(
        f"/api/v1/jobs/{job_id}",
        json={"title": "Updated"},
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    assert allowed.status_code in {200, 405}


def test_patch_requires_csrf_with_cookie():
    init_db()
    client = TestClient(app)
    csrf = _register(client)
    created = client.post(
        "/api/v1/jobs",
        json={
            "title": "Patch Me",
            "company_name": "Co",
            "job_description": "Description long enough for validation rules.",
        },
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    job_id = created.json()["id"]

    denied = client.patch(
        f"/api/v1/jobs/{job_id}",
        json={"title": "Nope"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert denied.status_code == 403

    ok = client.patch(
        f"/api/v1/jobs/{job_id}",
        json={"title": "Patched"},
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    assert ok.status_code == 200


def test_suffix_public_auth_path_not_exempt():
    init_db()
    client = TestClient(app)
    _register(client)
    fake_login = client.post(
        "/api/v1/legacy/auth/login",
        json={"email": "x@example.com", "password": "Secret123"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert fake_login.status_code == 403


def test_exact_login_route_exempt_without_csrf():
    init_db()
    client = TestClient(app)
    email = f"exempt-{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Secret123"},
    )
    assert login.status_code == 200


def test_outside_api_prefix_not_csrf_blocked_by_middleware():
    init_db()
    client = TestClient(app)
    _register(client)
    health = client.post("/health")
    assert health.status_code == 405


def test_api_prefix_only_with_cookie_requires_csrf():
    init_db()
    client = TestClient(app)
    _register(client)
    denied = client.post("/api/v1", headers={"Origin": _TRUSTED_ORIGIN})
    assert denied.status_code == 403