import uuid

import pytest
from jose import jwt, JWTError

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_hash_password_and_verify_roundtrip():
    hashed = hash_password("correct-horse-battery-staple")
    assert hashed != "correct-horse-battery-staple"
    assert verify_password("correct-horse-battery-staple", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correct-horse-battery-staple")
    assert verify_password("wrong-password", hashed) is False


def test_access_token_contains_expected_claims_and_expiry():
    user_id = uuid.uuid4()
    dept_id = uuid.uuid4()
    token = create_access_token(user_id=user_id, role="operations_manager", department_id=dept_id)

    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "operations_manager"
    assert payload["department_id"] == str(dept_id)
    assert payload["type"] == "access"

    lifetime_seconds = payload["exp"] - payload["iat"]
    assert lifetime_seconds == 15 * 60


def test_refresh_token_has_24_hour_expiry():
    user_id = uuid.uuid4()
    token = create_refresh_token(user_id=user_id)

    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "refresh"

    lifetime_seconds = payload["exp"] - payload["iat"]
    assert lifetime_seconds == 24 * 60 * 60


def test_decode_token_raises_on_garbage_token():
    with pytest.raises(JWTError):
        decode_token("not-a-real-token")
