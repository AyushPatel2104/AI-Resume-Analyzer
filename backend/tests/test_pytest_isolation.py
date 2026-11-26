"""Regression: ordinary pytest must not load live Supabase config from backend/.env."""

import os

from tests.conftest import apply_pytest_isolation_env


def test_pytest_env_forces_sqlite_database_url():
    apply_pytest_isolation_env()
    url = os.environ["DATABASE_URL"]
    assert url.startswith("sqlite:///")
    assert "pooler.supabase.com" not in url
    assert "postgres" not in url.lower() or "sqlite" in url.lower()


def test_pytest_env_forces_local_storage_backend():
    apply_pytest_isolation_env()
    assert os.environ["STORAGE_BACKEND"].strip().lower() == "local"


def test_pytest_env_clears_supabase_storage_settings():
    apply_pytest_isolation_env()
    assert not (os.environ.get("SUPABASE_URL") or "").strip()
    assert not (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    assert not (os.environ.get("SUPABASE_STORAGE_BUCKET") or "").strip()


def test_get_settings_reflects_isolated_pytest_env():
    from app.config import get_settings

    apply_pytest_isolation_env()
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.is_sqlite
    assert (settings.storage_backend or "").strip().lower() == "local"
    assert not (settings.supabase_url or "").strip()
    assert not (settings.supabase_service_role_key or "").strip()
    upload_root = settings.upload_dir.replace("\\", "/")
    assert "/ai-resume-analyzer-pytest/" in upload_root
    assert not upload_root.replace("\\", "/").endswith("/data/uploads")