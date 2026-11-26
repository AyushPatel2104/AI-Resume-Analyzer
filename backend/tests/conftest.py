import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _pytest_runtime_root() -> Path:
    root = Path(tempfile.gettempdir()) / "ai-resume-analyzer-pytest"
    root.mkdir(parents=True, exist_ok=True)
    return root


def apply_pytest_isolation_env() -> Path:
    """Override backend/.env so default pytest never hits live Supabase or ./data."""
    runtime = _pytest_runtime_root()
    db_path = runtime / "test.db"
    upload_dir = runtime / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["DEBUG"] = "true"
    os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-chars!!")
    os.environ["RATE_LIMIT_ENABLED"] = "false"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["STORAGE_BACKEND"] = "local"
    os.environ["UPLOAD_DIR"] = str(upload_dir)
    os.environ["SUPABASE_URL"] = ""
    os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
    os.environ["SUPABASE_STORAGE_BUCKET"] = ""
    return runtime


# Apply before any application imports in test modules.
apply_pytest_isolation_env()

from app.config import get_settings

get_settings.cache_clear()


def clear_client_auth_cookies(client) -> None:
    """Drop auth cookies so Bearer-only tests avoid cookie CSRF requirements."""
    client.cookies.clear()


@pytest.fixture(scope="session", autouse=True)
def _isolated_pytest_environment():
    apply_pytest_isolation_env()
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()