"""Vérifications hors base de la configuration et de la signature."""

from secrets import token_hex

import pytest
from pydantic import ValidationError

from app.core.config import JWTSettings
from app.core.identity import Role
from app.core.security import create_access_token, decode_access_token
from app.seeds.seed import SeedSettings


@pytest.mark.parametrize("key", [None, "", " " * 64, token_hex(15)])
def test_invalid_jwt_key(monkeypatch: pytest.MonkeyPatch, key: str | None) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    if key is not None:
        monkeypatch.setenv("JWT_SECRET_KEY", key)
    with pytest.raises(ValidationError) as error:
        JWTSettings(_env_file=None)
    if key and key.strip():
        assert key not in str(error.value)


def test_invalid_jwt_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_ALGORITHM", "HS512")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "0")
    with pytest.raises(ValidationError) as error:
        JWTSettings()
    assert error.value.error_count() == 2


def test_tokens_are_unique() -> None:
    a, b = (
        decode_access_token(create_access_token(42, Role.SENDER, 7)) for _ in range(2)
    )
    assert a.sub == "42" and a.ver == 7 and a.role == Role.SENDER
    assert a.exp - a.iat == 3600
    assert a.jti != b.jti


@pytest.mark.parametrize(
    ("environment", "allowed"),
    [
        ("production", "true"),
        ("staging", "true"),
        ("development", "false"),
        ("test", "false"),
    ],
)
def test_seed_not_authorized(
    monkeypatch: pytest.MonkeyPatch, environment: str, allowed: str
) -> None:
    for role in Role:
        monkeypatch.setenv(f"SEED_{role.value.upper()}_PASSWORD", token_hex(16))
    monkeypatch.setenv("APP_ENV", environment)
    monkeypatch.setenv("ALLOW_DEMO_SEED", allowed)
    with pytest.raises(ValidationError):
        SeedSettings()


@pytest.mark.parametrize("password", ["", " " * 12, token_hex(4)])
def test_invalid_seed_password(monkeypatch: pytest.MonkeyPatch, password: str) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
    for role in Role:
        monkeypatch.setenv(f"SEED_{role.value.upper()}_PASSWORD", token_hex(16))
    monkeypatch.setenv("SEED_DRIVER_PASSWORD", password)
    with pytest.raises(ValidationError):
        SeedSettings()
