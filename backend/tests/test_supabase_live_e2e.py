"""Optional live Supabase Storage E2E — never part of the default pytest run."""

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("SUPABASE_STORAGE_E2E") != "1",
    reason=(
        "Live Supabase E2E is opt-in only. Set SUPABASE_STORAGE_E2E=1 and run a dedicated "
        "manual/CI job with explicit safety checks; do not use default pytest."
    ),
)


def test_live_supabase_storage_e2e_placeholder():
    pytest.skip(
        "Use an approved one-off E2E runner with pre-flight checks; not wired into default CI."
    )