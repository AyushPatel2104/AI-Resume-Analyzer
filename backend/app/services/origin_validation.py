from urllib.parse import urlparse

from starlette.requests import Request

from app.config import Settings


def normalize_origin(origin: str) -> str | None:
    value = (origin or "").strip()
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"}:
        return None
    if not parsed.hostname:
        return None

    host = parsed.hostname.lower()
    port = parsed.port
    if port is None:
        port = 443 if parsed.scheme == "https" else 80
    if parsed.scheme == "http" and port == 80:
        return f"http://{host}"
    if parsed.scheme == "https" and port == 443:
        return f"https://{host}"
    return f"{parsed.scheme}://{host}:{port}"


def allowed_origin_set(settings: Settings) -> set[str]:
    allowed: set[str] = set()
    for raw in settings.cors_origin_list:
        normalized = normalize_origin(raw)
        if normalized:
            allowed.add(normalized)
    return allowed


def origin_from_referer(referer: str) -> str | None:
    value = (referer or "").strip()
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    return normalize_origin(f"{parsed.scheme}://{parsed.netloc}")


def request_has_trusted_origin(request: Request, settings: Settings) -> bool:
    allowed = allowed_origin_set(settings)
    if not allowed:
        return False

    origin_header = request.headers.get("origin")
    if origin_header:
        normalized = normalize_origin(origin_header)
        return normalized is not None and normalized in allowed

    referer_header = request.headers.get("referer")
    if referer_header:
        normalized = origin_from_referer(referer_header)
        return normalized is not None and normalized in allowed

    return False