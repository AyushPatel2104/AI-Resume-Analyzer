"""Resolve authenticated access tokens when Bearer and/or auth cookie are present."""

from fastapi import HTTPException, status
from starlette.requests import Request

from app.config import Settings
from app.services.auth import parse_verified_access_token
from app.services.csrf_request import auth_cookie_token, bearer_token_from_request

_CREDENTIALS_MISMATCH = "Session credentials mismatch."


def resolve_authenticated_access_token(request: Request, settings: Settings) -> str:
    """
    Choose the JWT for route authentication.

    - Bearer-only: valid Bearer when no auth cookie.
    - Cookie-only: valid cookie when no Bearer header token.
    - Both present: Bearer and cookie must verify to the same subject; Bearer JWT is used.
    - Invalid Bearer with valid cookie: cookie is used (CSRF middleware still applies when cookie present).
    - Invalid Bearer with no valid cookie: 401.
    """
    bearer_raw = bearer_token_from_request(request)
    cookie_raw = auth_cookie_token(request, settings)

    bearer_parsed = parse_verified_access_token(settings, bearer_raw) if bearer_raw else None
    cookie_parsed = parse_verified_access_token(settings, cookie_raw) if cookie_raw else None

    if bearer_raw:
        if bearer_parsed:
            bearer_sub, _ = bearer_parsed
            if cookie_raw:
                if not cookie_parsed:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid or expired token.",
                    )
                cookie_sub, _ = cookie_parsed
                if cookie_sub != bearer_sub:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail=_CREDENTIALS_MISMATCH,
                    )
            return bearer_raw
        if cookie_parsed:
            return cookie_raw
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
        )

    if cookie_parsed:
        return cookie_raw

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.")