import os

import pytest
from sqlalchemy import create_engine, text

pytestmark = pytest.mark.skipif(
    not os.getenv("POSTGRES_TEST_URL"),
    reason="Set POSTGRES_TEST_URL to run PostgreSQL smoke test (e.g. docker compose up db).",
)


def test_postgres_connect_and_create_tables():
    url = os.environ["POSTGRES_TEST_URL"]
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar() == 1

    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        inspector = inspect(conn)
        for table in ("users", "resumes", "jobs", "analyses", "applications"):
            assert inspector.has_table(table)
        conn.execute(
            text(
                """
                INSERT INTO users (id, email, password_hash, full_name, is_active)
                VALUES ('00000000-0000-4000-8000-000000000001', 'pg-smoke@example.com', 'hash', 'Pg', true)
                ON CONFLICT (email) DO NOTHING
                """
            )
        )
        conn.commit()
