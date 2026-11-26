import io
import uuid
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.main import app
from app.models import Analysis, Application, Job, Resume, User
from app.services.auth import verify_password
from app.services.csrf import CSRF_RESPONSE_HEADER
from tests.conftest import clear_client_auth_cookies

client = TestClient(app)
_TRUSTED_ORIGIN = "http://localhost:3000"


def _register(email: str | None = None, password: str = "Secret123", full_name: str = "Test User"):
    email = email or f"acct-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    if response.status_code == 201:
        clear_client_auth_cookies(client)
    return response, email


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("Resume", 0)
    doc.add_paragraph("Skills: Python")
    doc.add_heading("Experience", level=1)
    doc.add_paragraph("Built APIs with FastAPI and Python for production services.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _upload_resume(token: str) -> dict:
    response = client.post(
        "/api/v1/resumes",
        headers=_auth_headers(token),
        files={
            "resume": (
                "cv.docx",
                _make_docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_job(token: str) -> dict:
    response = client.post(
        "/api/v1/jobs",
        headers=_auth_headers(token),
        json={
            "title": "Backend Engineer",
            "company_name": "Acme",
            "job_description": "Python and FastAPI required. Build APIs and services for production.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_patch_me_requires_auth():
    init_db()
    isolated = TestClient(app)
    response = isolated.patch("/api/v1/auth/me", json={"full_name": "Nobody"})
    assert response.status_code == 401


def test_patch_me_updates_full_name():
    init_db()
    reg, _email = _register()
    token = reg.json()["access_token"]
    patched = client.patch(
        "/api/v1/auth/me",
        json={"full_name": "  Updated Name  "},
        headers=_auth_headers(token),
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["full_name"] == "Updated Name"
    assert "password_hash" not in body


def test_change_password_success_and_verifies_hash():
    init_db()
    reg, email = _register(password="Secret123")
    token = reg.json()["access_token"]
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "Secret123", "new_password": "Secret456"},
        headers=_auth_headers(token),
    )
    assert response.status_code == 204

    db: Session = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).one()
        assert verify_password("Secret456", user.password_hash)
        assert not verify_password("Secret123", user.password_hash)
    finally:
        db.close()

    login_old = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Secret123"},
    )
    assert login_old.status_code == 401
    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Secret456"},
    )
    assert login_new.status_code == 200


def test_change_password_wrong_current_password():
    init_db()
    reg, _email = _register()
    token = reg.json()["access_token"]
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "WrongPass1", "new_password": "Secret456"},
        headers=_auth_headers(token),
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Current password is incorrect."


def test_change_password_weak_new_password_rejected():
    init_db()
    reg, _email = _register()
    token = reg.json()["access_token"]
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "Secret123", "new_password": "short"},
        headers=_auth_headers(token),
    )
    assert response.status_code == 422


def test_delete_account_wrong_password():
    init_db()
    reg, _email = _register()
    token = reg.json()["access_token"]
    response = client.request(
        "DELETE",
        "/api/v1/auth/account",
        json={"password": "WrongPass1"},
        headers=_auth_headers(token),
    )
    assert response.status_code == 401


def test_delete_account_removes_user_and_data():
    init_db()
    reg, email = _register()
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]

    _upload_resume(token)

    deleted = client.request(
        "DELETE",
        "/api/v1/auth/account",
        json={"password": "Secret123"},
        headers=_auth_headers(token),
    )
    assert deleted.status_code == 204

    db: Session = SessionLocal()
    try:
        assert db.query(User).filter(User.id == user_id).one_or_none() is None
        assert db.query(Resume).filter(Resume.user_id == user_id).count() == 0
    finally:
        db.close()

    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Secret123"})
    assert login.status_code == 401


def test_delete_account_cascades_jobs_applications_and_analyses():
    init_db()
    reg, email = _register()
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]

    resume = _upload_resume(token)
    job = _create_job(token)
    application = client.post(
        "/api/v1/applications",
        headers=_auth_headers(token),
        json={"job_id": job["id"], "resume_id": resume["id"]},
    )
    assert application.status_code == 201, application.text
    app_id = application.json()["id"]

    analyzed = client.post(
        "/api/v1/analyze",
        headers=_auth_headers(token),
        data={"resume_id": resume["id"], "job_id": job["id"]},
    )
    assert analyzed.status_code == 200, analyzed.text
    analysis_id = analyzed.json()["analysis_id"]

    db: Session = SessionLocal()
    try:
        assert db.query(User).filter(User.id == user_id).one()
        assert db.query(Resume).filter(Resume.id == resume["id"]).one()
        assert db.query(Job).filter(Job.id == job["id"]).one()
        assert db.query(Application).filter(Application.id == app_id).one()
        assert db.query(Analysis).filter(Analysis.id == analysis_id).one()
        assert db.query(Analysis).filter(Analysis.user_id == user_id).count() == 1
    finally:
        db.close()

    deleted = client.request(
        "DELETE",
        "/api/v1/auth/account",
        json={"password": "Secret123"},
        headers=_auth_headers(token),
    )
    assert deleted.status_code == 204

    db = SessionLocal()
    try:
        assert db.query(User).filter(User.id == user_id).count() == 0
        assert db.query(Resume).filter(Resume.id == resume["id"]).count() == 0
        assert db.query(Job).filter(Job.id == job["id"]).count() == 0
        assert db.query(Application).filter(Application.id == app_id).count() == 0
        assert db.query(Analysis).filter(Analysis.id == analysis_id).count() == 0
        assert db.query(Analysis).filter(Analysis.user_id == user_id).count() == 0
    finally:
        db.close()

    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Secret123"})
    assert login.status_code == 401


def test_delete_account_fails_when_storage_delete_fails():
    init_db()
    reg, _email = _register()
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]

    _upload_resume(token)

    with patch("app.services.account.get_storage_provider") as mock_provider:
        mock_provider.return_value.delete.return_value = False
        response = client.request(
            "DELETE",
            "/api/v1/auth/account",
            json={"password": "Secret123"},
            headers=_auth_headers(token),
        )
    assert response.status_code == 503

    db: Session = SessionLocal()
    try:
        assert db.query(User).filter(User.id == user_id).one() is not None
    finally:
        db.close()


def test_delete_account_aborts_when_second_resume_storage_delete_fails():
    init_db()
    reg, _email = _register()
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]

    first = _upload_resume(token)
    second = _upload_resume(token)

    call_counter = {"n": 0}

    def delete_side_effect(*_args, **_kwargs):
        call_counter["n"] += 1
        return call_counter["n"] == 1

    with patch("app.services.account.get_storage_provider") as mock_provider:
        mock_provider.return_value.delete.side_effect = delete_side_effect
        response = client.request(
            "DELETE",
            "/api/v1/auth/account",
            json={"password": "Secret123"},
            headers=_auth_headers(token),
        )
    assert response.status_code == 503

    db: Session = SessionLocal()
    try:
        assert db.query(User).filter(User.id == user_id).one() is not None
        assert db.query(Resume).filter(Resume.id == first["id"]).one() is not None
        assert db.query(Resume).filter(Resume.id == second["id"]).one() is not None
    finally:
        db.close()


def test_patch_me_requires_csrf_with_cookie():
    init_db()
    isolated = TestClient(app)
    reg = isolated.post(
        "/api/v1/auth/register",
        json={"email": f"csrf-{uuid.uuid4().hex[:8]}@example.com", "password": "Secret123"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert reg.status_code == 201
    csrf = reg.headers.get(CSRF_RESPONSE_HEADER)
    denied = isolated.patch(
        "/api/v1/auth/me",
        json={"full_name": "Nope"},
        headers={"Origin": _TRUSTED_ORIGIN},
    )
    assert denied.status_code == 403
    allowed = isolated.patch(
        "/api/v1/auth/me",
        json={"full_name": "Cookie User"},
        headers={"Origin": _TRUSTED_ORIGIN, CSRF_RESPONSE_HEADER: csrf},
    )
    assert allowed.status_code == 200
    assert allowed.json()["full_name"] == "Cookie User"