import uuid

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.services.file_storage import LocalFileStorage
from app.services.storage_keys import build_object_key, build_stored_reference, sanitize_resume_filename
from app.services.storage_provider import get_storage_provider
from app.services.supabase_storage import SupabaseStorage, validate_supabase_settings


def _supabase_settings() -> Settings:
    return Settings(
        debug=True,
        storage_backend="supabase",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="test-service-role-key",
        supabase_storage_bucket="resumes",
        supabase_storage_timeout_seconds=5.0,
    )


def test_sanitize_resume_filename_rejects_traversal():
    assert sanitize_resume_filename("../../etc/passwd") is None
    assert sanitize_resume_filename("resume.pdf") == "resume.pdf"


def test_build_object_key_user_scoped():
    user_id = str(uuid.uuid4())
    resume_id = str(uuid.uuid4())
    file_id = str(uuid.uuid4())
    key = build_object_key(user_id, resume_id, file_id, "cv.docx")
    assert key.startswith(f"{user_id}/{resume_id}/")
    assert key.endswith("_cv.docx")


def test_stored_reference_is_opaque():
    ref = build_stored_reference("resumes", "user/resume/file.pdf")
    assert ref.startswith("supabase:resumes/")
    assert "https://" not in ref


def test_supabase_upload_success():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())
    resume_id = str(uuid.uuid4())

    def fake_request(method, url, settings=None, **kwargs):
        assert method == "POST"
        assert "/storage/v1/object/resumes/" in url
        assert user_id in url
        assert resume_id in url
        assert kwargs["headers"]["Authorization"].startswith("Bearer ")
        return httpx.Response(200, content=b"{}")

    storage = SupabaseStorage(request=fake_request)
    ref = storage.save_bytes(
        settings,
        b"%PDF-sample",
        "resume.pdf",
        owner_user_id=user_id,
        object_id=resume_id,
    )
    assert ref is not None
    assert ref.startswith("supabase:resumes/")
    assert user_id in ref


def test_supabase_upload_timeout():
    settings = _supabase_settings()

    def fake_request(method, url, settings=None, **kwargs):
        raise httpx.TimeoutException("timed out")

    storage = SupabaseStorage(request=fake_request)
    ref = storage.save_bytes(
        settings,
        b"data",
        "resume.pdf",
        owner_user_id=str(uuid.uuid4()),
        object_id=str(uuid.uuid4()),
    )
    assert ref is None


def test_supabase_upload_rejects_invalid_filename():
    settings = _supabase_settings()
    storage = SupabaseStorage(request=lambda *a, **k: httpx.Response(200))
    ref = storage.save_bytes(
        settings,
        b"data",
        "../evil.pdf",
        owner_user_id=str(uuid.uuid4()),
        object_id=str(uuid.uuid4()),
    )
    assert ref is None


def test_supabase_delete_success():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())
    resume_id = str(uuid.uuid4())
    calls: list[str] = []

    def fake_request(method, url, settings=None, **kwargs):
        calls.append(method)
        return httpx.Response(204)

    storage = SupabaseStorage(request=fake_request)
    key = build_object_key(user_id, resume_id, str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("resumes", key)
    assert storage.delete(settings, ref, owner_user_id=user_id) is True
    assert calls == ["DELETE"]


def test_supabase_delete_idempotent_on_404():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())

    def fake_request(method, url, settings=None, **kwargs):
        return httpx.Response(404)

    storage = SupabaseStorage(request=fake_request)
    key = build_object_key(user_id, str(uuid.uuid4()), str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("resumes", key)
    assert storage.delete(settings, ref, owner_user_id=user_id) is True


def test_supabase_delete_blocks_cross_user():
    settings = _supabase_settings()
    owner = str(uuid.uuid4())
    other = str(uuid.uuid4())
    called = {"n": 0}

    def fake_request(method, url, settings=None, **kwargs):
        called["n"] += 1
        return httpx.Response(204)

    storage = SupabaseStorage(request=fake_request)
    key = build_object_key(owner, str(uuid.uuid4()), str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("resumes", key)
    assert storage.delete(settings, ref, owner_user_id=other) is False
    assert called["n"] == 0


def test_supabase_read_rejects_mismatched_bucket():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())
    key = build_object_key(user_id, str(uuid.uuid4()), str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("other-bucket", key)
    storage = SupabaseStorage(request=lambda *a, **k: httpx.Response(200, content=b"x"))
    assert storage.read_bytes(settings, ref, owner_user_id=user_id) is None


def test_supabase_read_rejects_malformed_reference():
    settings = _supabase_settings()
    storage = SupabaseStorage(request=lambda *a, **k: httpx.Response(200, content=b"x"))
    assert storage.read_bytes(settings, "supabase:nobucketonly", owner_user_id=str(uuid.uuid4())) is None


def test_supabase_read_blocks_cross_user():
    settings = _supabase_settings()
    owner = str(uuid.uuid4())
    key = build_object_key(owner, str(uuid.uuid4()), str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("resumes", key)
    storage = SupabaseStorage(request=lambda *a, **k: httpx.Response(200, content=b"x"))
    assert storage.read_bytes(settings, ref, owner_user_id=str(uuid.uuid4())) is None


def test_supabase_delete_rejects_mismatched_bucket():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())
    key = build_object_key(user_id, str(uuid.uuid4()), str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("wrong-bucket", key)
    storage = SupabaseStorage(request=lambda *a, **k: httpx.Response(204))
    assert storage.delete(settings, ref, owner_user_id=user_id) is False


def test_supabase_delete_failure_returns_false():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())
    key = build_object_key(user_id, str(uuid.uuid4()), str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("resumes", key)

    def fake_request(method, url, settings=None, **kwargs):
        return httpx.Response(503)

    storage = SupabaseStorage(request=fake_request)
    assert storage.delete(settings, ref, owner_user_id=user_id) is False


def test_supabase_read_bytes_authenticated_namespace():
    settings = _supabase_settings()
    user_id = str(uuid.uuid4())
    resume_id = str(uuid.uuid4())
    key = build_object_key(user_id, resume_id, str(uuid.uuid4()), "resume.pdf")
    ref = build_stored_reference("resumes", key)

    def fake_request(method, url, settings=None, **kwargs):
        assert method == "GET"
        return httpx.Response(200, content=b"file-bytes")

    storage = SupabaseStorage(request=fake_request)
    data = storage.read_bytes(settings, ref, owner_user_id=user_id)
    assert data == b"file-bytes"


def test_validate_supabase_settings_missing():
    settings = Settings(debug=True, storage_backend="supabase")
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        validate_supabase_settings(settings)


def test_production_supabase_config_required():
    with pytest.raises(ValidationError):
        Settings(
            debug=False,
            jwt_secret_key="x" * 32,
            cors_origins="https://app.example.com",
            database_url="postgresql+psycopg2://user:pass@db.example.com:5432/postgres",
            storage_backend="supabase",
        )


def test_local_storage_backward_compatible(tmp_path):
    settings = Settings(debug=True, upload_dir=str(tmp_path), storage_backend="local")
    storage = LocalFileStorage()
    ref = storage.save_bytes(
        settings,
        b"hello",
        "resume.pdf",
        owner_user_id="user-1",
        object_id="resume-1",
    )
    assert ref is not None
    assert not ref.startswith("supabase:")
    assert storage.read_bytes(settings, ref, owner_user_id="user-1") == b"hello"
    assert storage.delete(settings, ref, owner_user_id="user-1") is True
    assert storage.read_bytes(settings, ref, owner_user_id="user-1") is None


def test_default_factory_uses_local_without_supabase_creds():
    get_settings.cache_clear()
    provider = get_storage_provider(Settings(debug=True, storage_backend="local"))
    assert isinstance(provider, LocalFileStorage)
    get_settings.cache_clear()