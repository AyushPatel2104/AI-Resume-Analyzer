import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import Settings, get_settings
from app.services.csrf_request import (
    auth_cookie_token,
    has_valid_bearer,
    is_public_auth_path,
    is_unsafe_method,
    verify_cookie_csrf,
)
from app.services.origin_validation import request_has_trusted_origin

logger = logging.getLogger(__name__)

_CSRF_FORBIDDEN_DETAIL = "Cross-site request rejected."


class CsrfEnforcementMiddleware(BaseHTTPMiddleware):
    """
    Enforce CSRF + trusted Origin/Referer for cookie-authenticated unsafe requests.

    Migration policy (Bearer + cookie):
    - If an auth cookie is present, CSRF + trusted Origin/Referer are required (cookie JWT),
      even when a valid Bearer header is also sent.
    - An **invalid** Bearer header does **not** bypass cookie CSRF enforcement.
    - Bearer-only requests (no auth cookie) may bypass CSRF temporarily (pre-B2d).
    - Login/register are exempt only on their exact API routes.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        settings = get_settings()
        if not settings.csrf_enforcement_enabled:
            return await call_next(request)

        if not is_unsafe_method(request.method):
            return await call_next(request)

        path = request.url.path
        api_prefix = settings.api_prefix.rstrip("/")
        if not path.startswith(api_prefix + "/") and path != api_prefix:
            return await call_next(request)

        if is_public_auth_path(path, settings):
            return await call_next(request)

        cookie_present = bool(auth_cookie_token(request, settings))
        if cookie_present:
            if not request_has_trusted_origin(request, settings):
                return JSONResponse(status_code=403, content={"detail": _CSRF_FORBIDDEN_DETAIL})
            if not verify_cookie_csrf(request, settings):
                return JSONResponse(status_code=403, content={"detail": _CSRF_FORBIDDEN_DETAIL})
            return await call_next(request)

        if has_valid_bearer(request, settings):
            return await call_next(request)

        return await call_next(request)