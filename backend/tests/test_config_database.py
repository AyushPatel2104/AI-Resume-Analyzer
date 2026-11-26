import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings

_POSTGRES_URL = "postgresql+psycopg2://app_user:secret@db.example.com:5432/resume_analyzer?sslmode=require"


def test_local_default_remains_sqlite():
    s = Settings(_env_file=None, debug=True)
    assert s.database_url.startswith("sqlite")
    assert s.is_sqlite
    assert s.db_pool_size == 2
    assert s.db_max_overflow == 2


def test_production_rejects_sqlite_database_url():
    with pytest.raises(ValidationError) as exc:
        Settings(
            debug=False,
            jwt_secret_key="x" * 32,
            cors_origins="https://app.example.com",
            database_url="sqlite:///./data/resume_analyzer.db",
        )
    assert "PostgreSQL" in str(exc.value)


def test_production_requires_postgresql_scheme():
    with pytest.raises(ValidationError) as exc:
        Settings(
            debug=False,
            jwt_secret_key="x" * 32,
            cors_origins="https://app.example.com",
            database_url="mysql://user:pass@localhost/db",
        )
    assert "postgresql" in str(exc.value).lower()


def test_production_accepts_postgresql_url():
    s = Settings(
        debug=False,
        jwt_secret_key="x" * 32,
        cors_origins="https://app.example.com",
        database_url=_POSTGRES_URL,
    )
    assert s.is_postgres
    assert s.db_pool_size == 2


def test_production_database_url_validation_does_not_echo_secrets(monkeypatch):
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 32)
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://user:supersecret@:5432/db")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError) as exc:
            get_settings()
        message = str(exc.value).lower()
        assert "supersecret" not in message
        assert "host" in message
    finally:
        get_settings.cache_clear()


def test_db_pool_settings_configurable():
    s = Settings(
        debug=False,
        jwt_secret_key="x" * 32,
        cors_origins="https://app.example.com",
        database_url=_POSTGRES_URL,
        db_pool_size=3,
        db_max_overflow=1,
    )
    assert s.db_pool_size == 3
    assert s.db_max_overflow == 1