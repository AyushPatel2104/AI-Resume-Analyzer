"""CSRF enforcement helpers for cookie-authenticated unsafe requests."""

from fastapi import HTTPException
from starlette.requests import Request

from app.config import Settings
from app.services.auth import parse_verified_access_token
from app.services.csrf import CSRF_RESPONSE_HEADER, verify_csrf_token

_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def is_unsafe_method(method: str) -> bool:
    return method.upper() in _UNSAFE_METHODS


def _api_root(settings: Settings) -> str:
    return settings.api_prefix.rstrip("/")


def is_public_auth_path(path: str, settings: Settings) -> bool:
    root = _api_root(settings)
    return path == f"{root}/auth/register" or path == f"{root}/auth/login"


def is_logout_path(path: str, settings: Settings) -> bool:
    return path == f"{_api_root(settings)}/auth/logout"


def bearer_token_from_request(request: Request) -> str | None:
    auth = request.headers.get("authorization")
    if not auth:
        return None
    scheme, _, token = auth.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def has_valid_bearer(request: Request, settings: Settings) -> bool:
    token = bearer_token_from_request(request)
    if not token:
        return False
    return parse_verified_access_token(settings, token) is not None


def auth_cookie_token(request: Request, settings: Settings) -> str | None:
    return request.cookies.get(settings.auth_cookie_name)


def csrf_header_token(request: Request) -> str | None:
    value = request.headers.get(CSRF_RESPONSE_HEADER)
    if value is None:
        value = request.headers.get(CSRF_RESPONSE_HEADER.lower())
    return value.strip() if value else None


def verify_cookie_csrf(request: Request, settings: Settings) -> bool:
    cookie_token = auth_cookie_token(request, settings)
    if not cookie_token:
        return False
    verified = parse_verified_access_token(settings, cookie_token)
    if not verified:
        return False
    subject, _ = verified
    csrf_token = csrf_header_token(request)
    if not csrf_token:
        return False
    return verify_csrf_token(settings, csrf_token, cookie_token, subject)


def resolve_session_access_token(request: Request, settings: Settings) -> str | None:
    """JWT for CSRF refresh; applies the same Bearer/cookie alignment rules as route auth."""
    from app.services.request_auth import resolve_authenticated_access_token

    try:
        return resolve_authenticated_access_token(request, settings)
    except HTTPException:
        return None