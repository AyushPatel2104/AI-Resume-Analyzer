from starlette.responses import Response

from app.config import Settings


def _cookie_common_kwargs(settings: Settings) -> dict[str, str | bool]:
    kwargs: dict[str, str | bool] = {
        "key": settings.auth_cookie_name,
        "path": settings.auth_cookie_path,
        "httponly": settings.auth_cookie_httponly,
        "secure": settings.auth_cookie_secure_resolved,
        "samesite": settings.auth_cookie_samesite,
    }
    if settings.auth_cookie_domain:
        kwargs["domain"] = settings.auth_cookie_domain
    return kwargs


def set_auth_access_cookie(response: Response, settings: Settings, access_token: str) -> None:
    response.set_cookie(
        **_cookie_common_kwargs(settings),
        value=access_token,
        max_age=settings.auth_cookie_max_age_seconds,
    )


def clear_auth_access_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(**_cookie_common_kwargs(settings))