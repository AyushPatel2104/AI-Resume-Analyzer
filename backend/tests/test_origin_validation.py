import pytest
from starlette.requests import Request

from app.config import Settings
from app.services.origin_validation import (
    allowed_origin_set,
    normalize_origin,
    origin_from_referer,
    request_has_trusted_origin,
)

_DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


def _settings(*, origins: str = _DEFAULT_ORIGINS) -> Settings:
    return Settings(_env_file=None, debug=True, cors_origins=origins)


def _request(headers: list[tuple[bytes, bytes]]) -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/jobs",
        "headers": headers,
    }
    return Request(scope)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("http://localhost:3000", "http://localhost:3000"),
        ("http://LOCALHOST:3000", "http://localhost:3000"),
        ("https://localhost:443", "https://localhost"),
        ("http://localhost:3001", "http://localhost:3001"),
        ("http://localhost", "http://localhost"),
    ],
)
def test_normalize_origin_scheme_host_port(raw, expected):
    assert normalize_origin(raw) == expected


def test_normalize_rejects_null_origin():
    assert normalize_origin("null") is None


def test_normalize_rejects_userinfo_attack_hostname():
    parsed = normalize_origin("http://trusted@evil.localhost:3000")
    assert parsed == "http://evil.localhost:3000"
    settings = _settings()
    allowed = allowed_origin_set(settings)
    assert parsed not in allowed


def test_untrusted_origin_with_trusted_referer_rejects():
    settings = _settings()
    req = _request(
        [
            (b"origin", b"http://evil.localhost:3000"),
            (b"referer", b"http://localhost:3000/dashboard"),
        ]
    )
    assert request_has_trusted_origin(req, settings) is False


def test_referer_fallback_when_origin_absent():
    settings = _settings()
    req = _request([(b"referer", b"http://localhost:3000/app")])
    assert request_has_trusted_origin(req, settings) is True


def test_trailing_dot_hostname_not_trusted_by_default():
    settings = _settings()
    dotted = "http://localhost.:3000"
    assert normalize_origin(dotted) == "http://localhost.:3000"
    assert request_has_trusted_origin(
        _request([(b"origin", dotted.encode())]),
        settings,
    ) is False


def test_ipv6_origin_when_listed():
    settings = _settings(origins="http://[::1]:3000,http://localhost:3000")
    normalized = normalize_origin("http://[::1]:3000")
    assert normalized == "http://::1:3000"
    assert normalized in allowed_origin_set(settings)
    req = _request([(b"origin", b"http://[::1]:3000")])
    assert request_has_trusted_origin(req, settings) is True


def test_malformed_url_rejected():
    assert normalize_origin("not-a-url") is None
    assert origin_from_referer("::::") is None
    settings = _settings()
    assert request_has_trusted_origin(_request([(b"origin", b"::::")]), settings) is False


def test_lookalike_suffix_rejected():
    settings = _settings()
    req = _request([(b"origin", b"http://evil.localhost:3000")])
    assert request_has_trusted_origin(req, settings) is False


def test_missing_origin_and_referer_rejected():
    settings = _settings()
    assert request_has_trusted_origin(_request([]), settings) is False