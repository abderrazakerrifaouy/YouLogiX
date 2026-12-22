from secrets import token_hex

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import get_jwt_settings
from app.core.errors import ExpiredTokenError, InvalidTokenError
from app.core.identity import Role
from app.core.models import User
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.features.auth.mapper import to_read
from app.features.auth.schema import UserCreate


def test_argon2id_verification() -> None:
    password = token_hex(16)
    encoded = hash_password(password)
    assert encoded.startswith("$argon2id$")
    assert verify_password(password, encoded)
    assert not verify_password(token_hex(16), encoded)
    assert not verify_password(password, None)


def test_valid_expired_and_forged_jwt() -> None:
    token = create_access_token(27, Role.DRIVER, 4)
    claims = decode_access_token(token)
    assert (claims.sub, claims.role, claims.ver) == ("27", Role.DRIVER, 4)
    key = get_jwt_settings().secret_key.get_secret_value()
    payload = claims.model_dump(mode="json")
    with pytest.raises(ExpiredTokenError):
        decode_access_token(jwt.encode({**payload, "iat": 1, "exp": 2}, key))
    with pytest.raises(InvalidTokenError):
        decode_access_token(jwt.encode(payload, token_hex(32)))


def test_account_mapper_and_retired_role() -> None:
    user = User(
        id=1,
        email="a@example.org",
        password_hash=token_hex(30),
        role="sender",
        sender_id=4,
        token_version=2,
    )
    assert to_read(user).model_dump() == {
        "id": 1,
        "email": user.email,
        "role": "sender",
        "profile_id": 4,
    }
    user.role = "recipient"
    with pytest.raises(InvalidTokenError):
        to_read(user)
    with pytest.raises(ValidationError):
        UserCreate.model_validate(
            {
                "email": user.email,
                "password": token_hex(16),
                "role": "recipient",
                "profile_id": 4,
            }
        )
