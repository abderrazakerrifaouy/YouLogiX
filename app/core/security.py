"""Mots de passe Argon2id et jetons d’accès signés."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from secrets import token_hex
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pydantic import UUID4, BaseModel, Field, StrictInt

from app.core.config import get_jwt_settings
from app.core.errors import ExpiredTokenError, InvalidTokenError
from app.core.identity import Role

_passwords = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    return _passwords.hash(password)


@lru_cache
def _dummy_hash() -> str:
    return hash_password(token_hex(32))


def verify_password(password: str, password_hash: str | None) -> bool:
    """Effectue aussi une vérification Argon2 si l’adresse est inconnue."""
    valid = _passwords.verify(password, password_hash or _dummy_hash())
    return valid and bool(password_hash)


class AccessClaims(BaseModel):
    sub: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    role: Role
    iat: StrictInt
    exp: StrictInt
    jti: UUID4
    ver: StrictInt = Field(ge=0)


def create_access_token(user_id: int, role: Role, token_version: int) -> str:
    settings = get_jwt_settings()
    now = datetime.now(UTC)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role.value,
            "iat": now,
            "exp": expires,
            "jti": str(uuid4()),
            "ver": token_version,
        },
        settings.secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )


def decode_access_token(token: str) -> AccessClaims:
    settings = get_jwt_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[settings.algorithm],
            options={"require": list(AccessClaims.model_fields)},
        )
        claims = AccessClaims.model_validate(payload)
    except jwt.ExpiredSignatureError as exc:
        raise ExpiredTokenError() from exc
    except (
        jwt.InvalidTokenError,
        ValueError,
        TypeError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise InvalidTokenError() from exc
    if int(claims.sub) > 2**63 - 1 or claims.exp <= claims.iat:
        raise InvalidTokenError()
    return claims
