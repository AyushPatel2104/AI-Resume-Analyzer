import base64
import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.services.auth import create_access_token, parse_verified_access_token
from app.services import csrf as csrf_service
from app.services.csrf import issue_csrf_token, verify_csrf_token

_TEST_SETTINGS = Settings(
    _env_file=None,
    debug=True,
    jwt_secret_key="test-jwt-secret-key-at-least-32-chars!!",
    jwt_access_token_expire_minutes=120,
    csrf_token_expire_minutes=60,
)


def _user_id() -> str:
    return str(uuid.uuid4())


def _access_token(settings: Settings, subject: str, *, minutes: int = 30) -> str:
    return create_access_token(settings, subject, expires_delta=timedelta(minutes=minutes))


def test_valid_csrf_token_verifies():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    csrf = issue_csrf_token(_TEST_SETTINGS, token)
    assert csrf
    assert verify_csrf_token(_TEST_SETTINGS, csrf, token, subject)


def test_token_tampering_rejected():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    csrf = issue_csrf_token(_TEST_SETTINGS, token)
    assert csrf
    payload_part, _sig_part = csrf.split(".", 1)
    tampered = f"{payload_part}.{'A' * 20}"
    assert not verify_csrf_token(_TEST_SETTINGS, tampered, token, subject)


def test_wrong_signing_secret_rejected():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    csrf = issue_csrf_token(_TEST_SETTINGS, token)
    other = Settings(
        _env_file=None,
        debug=True,
        jwt_secret_key="different-secret-key-at-least-32-chars!!",
        jwt_access_token_expire_minutes=120,
        csrf_token_expire_minutes=60,
    )
    other_token = create_access_token(other, subject, expires_delta=timedelta(minutes=30))
    assert not verify_csrf_token(other, csrf, other_token, subject)


def test_different_jwt_same_user_rejected():
    subject = _user_id()
    token_a = _access_token(_TEST_SETTINGS, subject, minutes=30)
    token_b = _access_token(_TEST_SETTINGS, subject, minutes=45)
    assert token_a != token_b
    csrf_a = issue_csrf_token(_TEST_SETTINGS, token_a)
    assert csrf_a
    assert verify_csrf_token(_TEST_SETTINGS, csrf_a, token_a, subject)
    assert not verify_csrf_token(_TEST_SETTINGS, csrf_a, token_b, subject)


def test_different_user_subject_rejected():
    subject_a = _user_id()
    subject_b = _user_id()
    token = _access_token(_TEST_SETTINGS, subject_a)
    csrf = issue_csrf_token(_TEST_SETTINGS, token)
    assert csrf
    assert not verify_csrf_token(_TEST_SETTINGS, csrf, token, subject_b)


def test_expired_csrf_token_rejected():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject, minutes=30)
    fixed_now = datetime(2025, 1, 1, 12, 0, tzinfo=UTC)

    with patch.object(csrf_service, "datetime") as mock_dt:
        mock_dt.now.return_value = fixed_now
        mock_dt.UTC = UTC
        csrf = issue_csrf_token(_TEST_SETTINGS, token)
    assert csrf

    later = fixed_now + timedelta(hours=2)
    with patch.object(csrf_service, "datetime") as mock_dt:
        mock_dt.now.return_value = later
        mock_dt.UTC = UTC
        assert not verify_csrf_token(_TEST_SETTINGS, csrf, token, subject)


def test_expired_jwt_rejected():
    subject = _user_id()
    token = create_access_token(_TEST_SETTINGS, subject, expires_delta=timedelta(minutes=-5))
    assert parse_verified_access_token(_TEST_SETTINGS, token) is None
    assert issue_csrf_token(_TEST_SETTINGS, token) is None


def test_invalid_jwt_rejected():
    assert issue_csrf_token(_TEST_SETTINGS, "not-a-jwt") is None
    assert not verify_csrf_token(_TEST_SETTINGS, "abc.def", "not-a-jwt", "user-1")


def test_malformed_token_structure_rejected():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    assert not verify_csrf_token(_TEST_SETTINGS, "not-valid", token, subject)
    assert not verify_csrf_token(_TEST_SETTINGS, "a.b.c", token, subject)
    assert not verify_csrf_token(_TEST_SETTINGS, "%%%", token, subject)


def test_unsupported_version_rejected():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    now_unix = int(datetime.now(UTC).timestamp())
    verified = parse_verified_access_token(_TEST_SETTINGS, token)
    assert verified
    _, jwt_exp = verified
    payload = {
        "v": 99,
        "sub": subject,
        "jfh": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "iat": now_unix,
        "exp": min(now_unix + 3600, jwt_exp),
    }
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    secret = _TEST_SETTINGS.jwt_secret
    signing_key = hmac.new(b"ai-resume-analyzer.csrf.v1", secret.encode("utf-8"), hashlib.sha256).digest()
    signature = hmac.new(signing_key, payload_bytes, hashlib.sha256).digest()
    forged = (
        base64.urlsafe_b64encode(payload_bytes).rstrip(b"=").decode("ascii")
        + "."
        + base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    )
    assert not verify_csrf_token(_TEST_SETTINGS, forged, token, subject)


def test_csrf_expiry_capped_by_jwt_expiry():
    tight = Settings(
        _env_file=None,
        debug=True,
        jwt_secret_key="test-jwt-secret-key-at-least-32-chars!!",
        jwt_access_token_expire_minutes=120,
        csrf_token_expire_minutes=120,
    )
    subject = _user_id()
    token = create_access_token(tight, subject, expires_delta=timedelta(minutes=5))
    verified = parse_verified_access_token(tight, token)
    assert verified
    _, jwt_exp = verified
    csrf = issue_csrf_token(tight, token)
    assert csrf
    payload_part = csrf.split(".", 1)[0]
    padding = "=" * (-len(payload_part) % 4)
    payload = json.loads(base64.urlsafe_b64decode(payload_part + padding).decode("utf-8"))
    assert payload["exp"] <= jwt_exp


def test_future_issued_beyond_clock_skew_rejected():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    verified = parse_verified_access_token(_TEST_SETTINGS, token)
    assert verified
    _, jwt_exp = verified
    future_iat = int(datetime.now(UTC).timestamp()) + csrf_service._CLOCK_SKEW_SECONDS + 30
    payload = {
        "v": 1,
        "sub": subject,
        "jfh": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "iat": future_iat,
        "exp": min(future_iat + 300, jwt_exp),
    }
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    secret = _TEST_SETTINGS.jwt_secret
    signing_key = hmac.new(b"ai-resume-analyzer.csrf.v1", secret.encode("utf-8"), hashlib.sha256).digest()
    signature = hmac.new(signing_key, payload_bytes, hashlib.sha256).digest()
    forged = (
        base64.urlsafe_b64encode(payload_bytes).rstrip(b"=").decode("ascii")
        + "."
        + base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    )
    assert not verify_csrf_token(_TEST_SETTINGS, forged, token, subject)


def test_uses_constant_time_compare_digest():
    subject = _user_id()
    token = _access_token(_TEST_SETTINGS, subject)
    csrf = issue_csrf_token(_TEST_SETTINGS, token)
    assert csrf
    with patch("app.services.csrf.hmac.compare_digest", wraps=hmac.compare_digest) as compare:
        assert verify_csrf_token(_TEST_SETTINGS, csrf, token, subject)
        compare.assert_called()


def test_token_does_not_embed_raw_jwt_or_secret():
    subject = _user_id()
    secret = _TEST_SETTINGS.jwt_secret
    token = _access_token(_TEST_SETTINGS, subject)
    csrf = issue_csrf_token(_TEST_SETTINGS, token)
    assert csrf
    assert token not in csrf
    assert secret not in csrf


def test_two_independent_tokens_verify_only_against_respective_jwt():
    subject = _user_id()
    token_one = _access_token(_TEST_SETTINGS, subject, minutes=20)
    token_two = _access_token(_TEST_SETTINGS, subject, minutes=40)
    csrf_one = issue_csrf_token(_TEST_SETTINGS, token_one)
    csrf_two = issue_csrf_token(_TEST_SETTINGS, token_two)
    assert csrf_one and csrf_two
    assert verify_csrf_token(_TEST_SETTINGS, csrf_one, token_one, subject)
    assert verify_csrf_token(_TEST_SETTINGS, csrf_two, token_two, subject)
    assert not verify_csrf_token(_TEST_SETTINGS, csrf_one, token_two, subject)
    assert not verify_csrf_token(_TEST_SETTINGS, csrf_two, token_one, subject)


def test_config_rejects_csrf_ttl_exceeding_jwt_ttl():
    with pytest.raises(ValidationError) as exc:
        Settings(
            _env_file=None,
            debug=True,
            jwt_access_token_expire_minutes=60,
            csrf_token_expire_minutes=61,
        )
    assert "CSRF_TOKEN_EXPIRE_MINUTES" in str(exc.value)


def test_config_rejects_non_positive_csrf_ttl():
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, debug=True, csrf_token_expire_minutes=0)
    assert "CSRF_TOKEN_EXPIRE_MINUTES" in str(exc.value)