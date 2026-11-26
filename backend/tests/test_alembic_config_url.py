from pathlib import Path

import pytest
from alembic.config import Config

from migrations.alembic_config import prepare_database_url_for_alembic_ini

ROOT = Path(__file__).resolve().parents[1]


def test_alembic_config_accepts_url_encoded_password_percentages():
    raw = "postgresql+psycopg2://user:pass%21x%23y@db.example.com:5432/postgres?sslmode=require"
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", prepare_database_url_for_alembic_ini(raw))
    assert cfg.get_main_option("sqlalchemy.url") == raw


def test_alembic_config_unescaped_percent_raises():
    raw = "postgresql+psycopg2://user:pass%21fail@db.example.com:5432/postgres"
    cfg = Config(str(ROOT / "alembic.ini"))
    with pytest.raises(ValueError, match="interpolation"):
        cfg.set_main_option("sqlalchemy.url", raw)


def test_prepare_database_url_unchanged_without_percent():
    url = "sqlite:///./data/resume_analyzer.db"
    assert prepare_database_url_for_alembic_ini(url) == url