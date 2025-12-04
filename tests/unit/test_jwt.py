import pytest

from app.security.jwt import create_access_token, decode_token


def test_jwt_round_trip():
    token = create_access_token(
        subject="user-1", email="user@example.com", role="USER", secret="secret-key", expires_minutes=5
    )
    payload = decode_token(token, "secret-key")

    assert payload["sub"] == "user-1"
    assert payload["email"] == "user@example.com"
    assert payload["role"] == "USER"


def test_jwt_invalid_secret():
    token = create_access_token(
        subject="user-1", email="user@example.com", role="USER", secret="secret-key", expires_minutes=5
    )
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        decode_token(token, "wrong-secret")
