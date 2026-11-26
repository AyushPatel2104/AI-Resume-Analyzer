"""Canonical object-key helpers for resume file storage (server-side only)."""

from __future__ import annotations

import re
from pathlib import Path


STORAGE_REF_PREFIX = "supabase:"
_UUID_FILENAME = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}_",
    re.IGNORECASE,
)


def sanitize_resume_filename(original_filename: str) -> str | None:
    if ".." in original_filename or "/" in original_filename or "\\" in original_filename:
        return None
    safe = Path(original_filename).name
    if not safe or safe in {".", ".."}:
        return None
    return safe


def build_object_key(owner_user_id: str, resume_id: str, file_id: str, safe_filename: str) -> str:
    """Object key: {user_id}/{resume_id}/{file_uuid}_{filename} — never client-supplied."""
    owner = owner_user_id.strip()
    resume = resume_id.strip()
    if not owner or not resume or not file_id or not safe_filename:
        raise ValueError("Invalid storage key components.")
    if "/" in owner or "/" in resume or ".." in owner or ".." in resume:
        raise ValueError("Invalid storage key namespace.")
    return f"{owner}/{resume}/{file_id}_{safe_filename}"


def build_stored_reference(bucket: str, object_key: str) -> str:
    bucket_name = bucket.strip()
    if not bucket_name or "/" in bucket_name:
        raise ValueError("Invalid storage bucket name.")
    if ".." in object_key or object_key.startswith("/"):
        raise ValueError("Invalid object key.")
    return f"{STORAGE_REF_PREFIX}{bucket_name}/{object_key}"


def parse_stored_reference(stored_path: str) -> tuple[str, str] | None:
    """Return (bucket, object_key) for supabase references; else None."""
    if not stored_path or not stored_path.startswith(STORAGE_REF_PREFIX):
        return None
    remainder = stored_path[len(STORAGE_REF_PREFIX) :]
    if "/" not in remainder:
        return None
    bucket, object_key = remainder.split("/", 1)
    if not bucket or not object_key:
        return None
    return bucket, object_key


def object_key_belongs_to_user(object_key: str, owner_user_id: str) -> bool:
    expected = f"{owner_user_id.strip()}/"
    return object_key.startswith(expected) and len(object_key) > len(expected)


def stored_reference_bucket_allowed(bucket: str, configured_bucket: str | None) -> bool:
    """Reject stored references that point at buckets other than the configured one."""
    expected = (configured_bucket or "").strip()
    if not expected or not bucket:
        return False
    return bucket == expected