"""Supabase Storage backend — server-side service role only (no browser credentials)."""

from __future__ import annotations

import logging
import uuid
from typing import Callable
from urllib.parse import quote

import httpx

from app.config import Settings
from app.services.storage_keys import (
    build_object_key,
    build_stored_reference,
    object_key_belongs_to_user,
    parse_stored_reference,
    sanitize_resume_filename,
    stored_reference_bucket_allowed,
)

logger = logging.getLogger(__name__)

_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _content_type_for_filename(safe_filename: str) -> str:
    ext = safe_filename.rsplit(".", 1)[-1].lower() if "." in safe_filename else ""
    dotted = f".{ext}" if ext else ""
    return _CONTENT_TYPES.get(dotted, "application/octet-stream")


def _supabase_base(settings: Settings) -> str:
    base = (settings.supabase_url or "").rstrip("/")
    if not base:
        raise RuntimeError("SUPABASE_URL is not configured.")
    return base


def _auth_headers(settings: Settings) -> dict[str, str]:
    key = settings.supabase_service_role_key
    if not key:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is not configured.")
    return {
        "Authorization": f"Bearer {key}",
        "apikey": key,
    }


def _encode_object_path(object_key: str) -> str:
    return "/".join(quote(part, safe="") for part in object_key.split("/"))


class SupabaseStorage:
    def __init__(self, *, request: Callable[..., httpx.Response] | None = None) -> None:
        self._request = request

    def _do_request(self, method: str, url: str, settings: Settings, **kwargs) -> httpx.Response:
        timeout = settings.supabase_storage_timeout_seconds
        if self._request is not None:
            return self._request(method, url, settings=settings, **kwargs)
        with httpx.Client(timeout=timeout) as client:
            return client.request(method, url, **kwargs)

    def save_bytes(
        self,
        settings: Settings,
        data: bytes,
        original_filename: str,
        *,
        owner_user_id: str,
        object_id: str,
    ) -> str | None:
        safe_filename = sanitize_resume_filename(original_filename)
        if not safe_filename:
            return None

        ext = safe_filename.rsplit(".", 1)[-1].lower() if "." in safe_filename else ""
        dotted = f".{ext}" if ext else ""
        if dotted not in settings.allowed_extension_set:
            return None

        if not owner_user_id.strip() or not object_id.strip():
            return None

        bucket = (settings.supabase_storage_bucket or "").strip()
        if not bucket:
            return None

        file_id = str(uuid.uuid4())
        try:
            object_key = build_object_key(owner_user_id, object_id, file_id, safe_filename)
        except ValueError:
            return None

        base = _supabase_base(settings)
        encoded = _encode_object_path(object_key)
        url = f"{base}/storage/v1/object/{quote(bucket, safe='')}/{encoded}"
        headers = {
            **_auth_headers(settings),
            "Content-Type": _content_type_for_filename(safe_filename),
            "x-upsert": "false",
        }
        try:
            response = self._do_request(
                "POST",
                url,
                settings,
                content=data,
                headers=headers,
            )
        except httpx.TimeoutException as exc:
            logger.warning(
                "supabase_storage upload timeout bucket=%s error_type=%s",
                bucket,
                type(exc).__name__,
            )
            return None
        except httpx.HTTPError as exc:
            logger.warning(
                "supabase_storage upload network_error bucket=%s error_type=%s detail=%s",
                bucket,
                type(exc).__name__,
                str(exc)[:250],
            )
            return None
        if response.status_code not in {200, 201}:
            logger.warning(
                "supabase_storage upload failed status=%s bucket=%s",
                response.status_code,
                bucket,
            )
            return None

        try:
            return build_stored_reference(bucket, object_key)
        except ValueError:
            return None

    def read_bytes(self, settings: Settings, stored_path: str, *, owner_user_id: str) -> bytes | None:
        parsed = parse_stored_reference(stored_path)
        if not parsed:
            return None
        bucket, object_key = parsed
        if not stored_reference_bucket_allowed(bucket, settings.supabase_storage_bucket):
            return None
        if not object_key_belongs_to_user(object_key, owner_user_id):
            return None

        base = _supabase_base(settings)
        encoded = _encode_object_path(object_key)
        url = f"{base}/storage/v1/object/{quote(bucket, safe='')}/{encoded}"
        headers = _auth_headers(settings)
        try:
            response = self._do_request("GET", url, settings, headers=headers)
        except httpx.TimeoutException:
            logger.warning("supabase_storage download timeout bucket=%s", bucket)
            return None
        except httpx.HTTPError:
            logger.warning("supabase_storage download network_error bucket=%s", bucket)
            return None

        if response.status_code != 200:
            logger.warning("supabase_storage download failed status=%s", response.status_code)
            return None
        return response.content

    def delete(
        self,
        settings: Settings,
        stored_path: str | None,
        *,
        owner_user_id: str | None = None,
    ) -> bool:
        if not stored_path:
            return True
        parsed = parse_stored_reference(stored_path)
        if not parsed:
            return False
        bucket, object_key = parsed
        if not stored_reference_bucket_allowed(bucket, settings.supabase_storage_bucket):
            return False
        if owner_user_id is not None and not object_key_belongs_to_user(object_key, owner_user_id):
            return False

        base = _supabase_base(settings)
        encoded = _encode_object_path(object_key)
        url = f"{base}/storage/v1/object/{quote(bucket, safe='')}/{encoded}"
        headers = _auth_headers(settings)
        try:
            response = self._do_request("DELETE", url, settings, headers=headers)
        except httpx.TimeoutException:
            logger.warning("supabase_storage delete timeout bucket=%s", bucket)
            return False
        except httpx.HTTPError:
            logger.warning("supabase_storage delete network_error bucket=%s", bucket)
            return False

        if response.status_code in {200, 204, 404}:
            return True
        logger.warning("supabase_storage delete failed status=%s", response.status_code)
        return False


def validate_supabase_settings(settings: Settings) -> None:
    missing: list[str] = []
    if not (settings.supabase_url or "").strip():
        missing.append("SUPABASE_URL")
    if not (settings.supabase_service_role_key or "").strip():
        missing.append("SUPABASE_SERVICE_ROLE_KEY")
    if not (settings.supabase_storage_bucket or "").strip():
        missing.append("SUPABASE_STORAGE_BUCKET")
    if missing:
        raise RuntimeError(
            "Supabase storage is not configured. Set: " + ", ".join(missing)
        )