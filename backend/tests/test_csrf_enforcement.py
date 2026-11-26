import uuid

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app
from app.services.csrf import CSRF_RESPONSE_HEADER, verify_csrf_token

_TRUSTED_ORIGIN = "http://localhost:3000"
_EVIL_ORIGIN = "http://evil.localhost:3000"
_WRONG_SCHEME = "https://localhost:3000"
_WRONG_PORT = "http://localhost:3001"


def _register_cookie_session(isolated: TestClient) -> tuple[str, str, str]:
    email = f"csrf-enf-{uuid.uuid4().hex[:8]}@example.com"
    reg = isolated.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Secret123", "full_name": "Enf User"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert reg.status_code == 201
    body = reg.json()
    csrf = reg.headers.get(CSRF_RESPONSE_HEADER)
    assert csrf
    return body["user"]["id"], body["access_token"], csrf


def _cookie_post(
    client: TestClient,
    path: str,
    *,
    csrf: str | None,
    origin: str | None = _TRUSTED_ORIGIN,
    referer: str | None = None,
    json_body: dict | None = None,
):
    headers: dict[str, str] = {}
    if origin is not None:
        headers["Origin"] = origin
    if referer is not None:
        headers["Referer"] = referer
    if csrf is not None:
        headers[CSRF_RESPONSE_HEADER] = csrf
    return client.post(path, json=json_body or {}, headers=headers)


def test_cookie_post_with_valid_csrf_and_origin_succeeds():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf=csrf)
    assert logout.status_code == 204


def test_missing_csrf_returns_403():
    init_db()
    isolated = TestClient(app)
    _register_cookie_session(isolated)
    logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf=None)
    assert logout.status_code == 403
    assert logout.json()["detail"] == "Cross-site request rejected."


def test_invalid_csrf_returns_403():
    init_db()
    isolated = TestClient(app)
    _register_cookie_session(isolated)
    logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf="not-a-valid-token")
    assert logout.status_code == 403


def test_csrf_bound_to_other_jwt_returns_403():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt_a, csrf_a = _register_cookie_session(isolated)
    isolated.post(
        "/api/v1/auth/register",
        json={"email": f"csrf-rebind-{uuid.uuid4().hex[:8]}@example.com", "password": "Secret123"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf=csrf_a)
    assert logout.status_code == 403


def test_csrf_wrong_user_returns_403():
    init_db()
    isolated_a = TestClient(app)
    _user_a, _jwt_a, csrf_a = _register_cookie_session(isolated_a)

    isolated_b = TestClient(app)
    _user_b, _jwt_b, csrf_b = _register_cookie_session(isolated_b)
    assert csrf_a != csrf_b

    logout = _cookie_post(isolated_a, "/api/v1/auth/logout", csrf=csrf_b)
    assert logout.status_code == 403


def test_untrusted_origin_returns_403():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf=csrf, origin=_EVIL_ORIGIN)
    assert logout.status_code == 403


def test_missing_origin_and_referer_returns_403():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    logout = isolated.post("/api/v1/auth/logout", headers={CSRF_RESPONSE_HEADER: csrf})
    assert logout.status_code == 403


def test_referer_fallback_when_origin_absent():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    logout = _cookie_post(
        isolated,
        "/api/v1/auth/logout",
        csrf=csrf,
        origin=None,
        referer=f"{_TRUSTED_ORIGIN}/dashboard",
    )
    assert logout.status_code == 204


def test_lookalike_origin_rejected():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf=csrf, origin=_EVIL_ORIGIN)
    assert logout.status_code == 403


def test_unexpected_scheme_or_port_rejected():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    for bad in (_WRONG_SCHEME, _WRONG_PORT):
        logout = _cookie_post(isolated, "/api/v1/auth/logout", csrf=csrf, origin=bad)
        assert logout.status_code == 403


def test_bearer_only_post_bypasses_csrf():
    init_db()
    isolated = TestClient(app)
    _user_id, jwt_token, _csrf = _register_cookie_session(isolated)
    isolated.cookies.clear()
    headers = {"Authorization": f"Bearer {jwt_token}"}
    logout = isolated.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 204


def test_valid_bearer_with_cookie_requires_csrf_and_origin():
    init_db()
    isolated = TestClient(app)
    _user_id, jwt_token, csrf = _register_cookie_session(isolated)
    headers = {"Authorization": f"Bearer {jwt_token}", "Origin": _EVIL_ORIGIN}
    logout = isolated.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 403

    logout_ok = isolated.post(
        "/api/v1/auth/logout",
        headers={
            "Authorization": f"Bearer {jwt_token}",
            "Origin": _TRUSTED_ORIGIN,
            CSRF_RESPONSE_HEADER: csrf,
        },
    )
    assert logout_ok.status_code == 204


def test_valid_bearer_with_cookie_missing_csrf_returns_403():
    init_db()
    isolated = TestClient(app)
    _user_id, jwt_token, _csrf = _register_cookie_session(isolated)
    logout = isolated.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {jwt_token}", "Origin": _TRUSTED_ORIGIN},
    )
    assert logout.status_code == 403


def test_different_user_bearer_and_cookie_on_mutation_returns_401():
    init_db()
    isolated_a = TestClient(app)
    _user_a, token_a, csrf_a = _register_cookie_session(isolated_a)

    isolated_b = TestClient(app)
    _user_b, _token_b, _csrf_b = _register_cookie_session(isolated_b)

    created = isolated_b.post(
        "/api/v1/jobs",
        json={
            "title": "Engineer",
            "company_name": "Test Co",
            "job_description": "Build things across the stack with modern tools.",
        },
        headers={
            "Authorization": f"Bearer {token_a}",
            "Origin": _TRUSTED_ORIGIN,
            CSRF_RESPONSE_HEADER: _csrf_b,
        },
    )
    assert created.status_code == 401
    assert created.json()["detail"] == "Session credentials mismatch."


def test_same_user_bearer_and_cookie_mutation_with_csrf_succeeds():
    init_db()
    isolated = TestClient(app)
    _user_id, jwt_token, csrf = _register_cookie_session(isolated)
    created = isolated.post(
        "/api/v1/jobs",
        json={
            "title": "Engineer",
            "company_name": "Test Co",
            "job_description": "Build things across the stack with modern tools.",
        },
        headers={
            "Authorization": f"Bearer {jwt_token}",
            "Origin": _TRUSTED_ORIGIN,
            CSRF_RESPONSE_HEADER: csrf,
        },
    )
    assert created.status_code == 201


def test_different_user_bearer_and_cookie_logout_requires_cookie_csrf():
    init_db()
    isolated_a = TestClient(app)
    _user_a, token_a, _csrf_a = _register_cookie_session(isolated_a)

    isolated_b = TestClient(app)
    _user_b, _token_b, csrf_b = _register_cookie_session(isolated_b)

    logout = isolated_b.post(
        "/api/v1/auth/logout",
        headers={
            "Authorization": f"Bearer {token_a}",
            "Origin": _TRUSTED_ORIGIN,
            CSRF_RESPONSE_HEADER: csrf_b,
        },
    )
    assert logout.status_code == 204


def test_invalid_bearer_with_cookie_requires_csrf():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    logout = isolated.post(
        "/api/v1/auth/logout",
        headers={
            "Authorization": "Bearer invalid.jwt.token",
            "Origin": _TRUSTED_ORIGIN,
            CSRF_RESPONSE_HEADER: csrf,
        },
    )
    assert logout.status_code == 204


def test_invalid_bearer_without_csrf_rejected():
    init_db()
    isolated = TestClient(app)
    _register_cookie_session(isolated)
    logout = isolated.post(
        "/api/v1/auth/logout",
        headers={"Authorization": "Bearer invalid.jwt.token", "Origin": _TRUSTED_ORIGIN},
    )
    assert logout.status_code == 403


def test_logout_without_cookie_still_succeeds():
    init_db()
    isolated = TestClient(app)
    logout = isolated.post("/api/v1/auth/logout")
    assert logout.status_code == 204


def test_get_endpoints_unaffected():
    init_db()
    isolated = TestClient(app)
    _register_cookie_session(isolated)
    me = isolated.get("/api/v1/auth/me")
    assert me.status_code == 200


def test_csrf_refresh_requires_trusted_origin_and_returns_header():
    init_db()
    isolated = TestClient(app)
    _user_id, jwt_token, _csrf = _register_cookie_session(isolated)
    bad = isolated.get("/api/v1/auth/csrf", headers={"Origin": _EVIL_ORIGIN})
    assert bad.status_code == 403
    refresh = isolated.get("/api/v1/auth/csrf", headers={"Origin": _TRUSTED_ORIGIN})
    assert refresh.status_code == 200
    new_csrf = refresh.headers.get(CSRF_RESPONSE_HEADER)
    assert new_csrf
    assert verify_csrf_token(get_settings(), new_csrf, jwt_token, _user_id)


def test_protected_mutation_with_cookie_csrf_and_origin():
    init_db()
    isolated = TestClient(app)
    _user_id, _jwt, csrf = _register_cookie_session(isolated)
    created = isolated.post(
        "/api/v1/jobs",
        json={
            "title": "Engineer",
            "company_name": "Test Co",
            "job_description": "Build things across the stack with modern tools.",
        },
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    assert created.status_code == 201