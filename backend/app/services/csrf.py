from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
from datetime import UTC, datetime
from typing import Any

from starlette.responses import Response

from app.config import Settings
from app.services.auth import parse_verified_access_token

CSRF_RESPONSE_HEADER = "X-CSRF-Token"

_CSRF_VERSION = 1
_CSRF_DOMAIN = b"ai-resume-analyzer.csrf.v1"
_CLOCK_SKEW_SECONDS = 60


def _csrf_signing_key(jwt_secret: str) -> bytes:
    return hmac.new(_CSRF_DOMAIN, jwt_secret.encode("utf-8"), hashlib.sha256).digest()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes | None:
    if not value:
        return None
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(value + padding)
    except (binascii.Error, ValueError):
        return None


def _jwt_fingerprint(access_token: str) -> str:
    return hashlib.sha256(access_token.encode("utf-8")).hexdigest()


def _sign_payload(payload_bytes: bytes, jwt_secret: str) -> bytes:
    return hmac.new(_csrf_signing_key(jwt_secret), payload_bytes, hashlib.sha256).digest()


def _serialize_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _csrf_expiry_unix(settings: Settings, jwt_exp_unix: int, now_unix: int) -> int:
    csrf_exp = now_unix + int(settings.csrf_token_expire_minutes) * 60
    return min(csrf_exp, jwt_exp_unix)


def apply_csrf_response_header(response: Response, settings: Settings, access_token: str) -> None:
    """Attach a CSRF token to an auth success response when issuance succeeds."""
    csrf_token = issue_csrf_token(settings, access_token)
    if csrf_token:
        response.headers[CSRF_RESPONSE_HEADER] = csrf_token


def issue_csrf_token(settings: Settings, access_token: str) -> str | None:
    verified = parse_verified_access_token(settings, access_token)
    if not verified:
        return None
    subject, jwt_exp = verified
    now_unix = int(datetime.now(UTC).timestamp())
    exp_unix = _csrf_expiry_unix(settings, jwt_exp, now_unix)
    if exp_unix <= now_unix:
        return None
    payload = {
        "v": _CSRF_VERSION,
        "sub": subject,
        "jfh": _jwt_fingerprint(access_token),
        "iat": now_unix,
        "exp": exp_unix,
    }
    payload_bytes = _serialize_payload(payload)
    signature = _sign_payload(payload_bytes, settings.jwt_secret)
    return f"{_b64url_encode(payload_bytes)}.{_b64url_encode(signature)}"


def _parse_csrf_token(csrf_token: str) -> tuple[dict[str, Any], bytes] | None:
    if not csrf_token or csrf_token.count(".") != 1:
        return None
    payload_part, signature_part = csrf_token.split(".", 1)
    payload_raw = _b64url_decode(payload_part)
    signature_raw = _b64url_decode(signature_part)
    if payload_raw is None or signature_raw is None:
        return None
    try:
        payload = json.loads(payload_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    return payload, signature_raw


def verify_csrf_token(settings: Settings, csrf_token: str, access_token: str, user_id: str) -> bool:
    if not user_id:
        return False
    verified = parse_verified_access_token(settings, access_token)
    if not verified:
        return False
    jwt_sub, jwt_exp = verified
    if jwt_sub != user_id:
        return False

    parsed = _parse_csrf_token(csrf_token)
    if not parsed:
        return False
    payload, provided_signature = parsed

    version = payload.get("v")
    if version != _CSRF_VERSION:
        return False

    sub = payload.get("sub")
    if not isinstance(sub, str) or sub != user_id:
        return False

    jfh = payload.get("jfh")
    if not isinstance(jfh, str) or jfh != _jwt_fingerprint(access_token):
        return False

    iat = payload.get("iat")
    exp = payload.get("exp")
    if not isinstance(iat, int) or not isinstance(exp, int):
        return False

    now_unix = int(datetime.now(UTC).timestamp())
    if iat > now_unix + _CLOCK_SKEW_SECONDS:
        return False
    if exp <= now_unix:
        return False
    if exp > jwt_exp:
        return False

    payload_bytes = _serialize_payload(payload)
    expected_signature = _sign_payload(payload_bytes, settings.jwt_secret)
    if not hmac.compare_digest(provided_signature, expected_signature):
        return False
    return True