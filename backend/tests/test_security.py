"""Unit tests for password hashing and JWT token lifecycle."""

from datetime import timedelta
from uuid import uuid4

import pytest

from app.core.security import (
    TokenValidationError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("StrongPass123")
    assert hashed != "StrongPass123"
    assert verify_password("StrongPass123", hashed) is True
    assert verify_password("WrongPass123", hashed) is False
    assert verify_password("", hashed) is False


def test_jwt_create_and_decode() -> None:
    user_id = uuid4()
    token = create_access_token(user_id)
    payload = decode_access_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"
    assert "jti" in payload


def test_jwt_rejects_expired_token() -> None:
    token = create_access_token(uuid4(), expires_delta=timedelta(seconds=-5))
    with pytest.raises(TokenValidationError):
        decode_access_token(token)


def test_jwt_rejects_tampered_token() -> None:
    token = create_access_token(uuid4())
    tampered = token[:-4] + "xxxx"
    with pytest.raises(TokenValidationError):
        decode_access_token(tampered)
