"""Safe Content-Disposition headers for downloadable resume files."""

from __future__ import annotations

import re
from urllib.parse import quote

_UNSAFE_HEADER_CHARS = re.compile(r'[\r\n\\"]')
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_download_filename(filename: str) -> tuple[str, str]:
    """Return (ascii fallback, utf-8 name) after removing header-injection characters."""
    raw = (filename or "").strip() or "resume"
    cleaned = _UNSAFE_HEADER_CHARS.sub("", raw)
    cleaned = _CONTROL_CHARS.sub("", cleaned)
    cleaned = cleaned.strip() or "resume"
    ascii_fallback = cleaned.encode("ascii", "ignore").decode() or "resume"
    ascii_fallback = ascii_fallback.replace(";", "").strip() or "resume"
    return ascii_fallback, cleaned


def build_attachment_content_disposition(filename: str) -> str:
    ascii_fallback, utf8_name = sanitize_download_filename(filename)
    encoded = quote(utf8_name, safe="")
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded}"