from functools import lru_cache
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LoggingSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    log_level: str = "INFO"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: SecretStr


@lru_cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()


class JWTSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JWT_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    secret_key: SecretStr
    algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=60, gt=0, le=525600)

    @field_validator("secret_key")
    @classmethod
    def validate_key(cls, key: SecretStr) -> SecretStr:
        raw = key.get_secret_value()
        if len(raw.strip().encode("utf-8")) < 32 or len(set(raw)) == 1:
            raise ValueError(
                "JWT_SECRET_KEY doit contenir au moins 32 octets aléatoires."
            )
        return key


@lru_cache
def get_jwt_settings() -> JWTSettings:
    return JWTSettings()


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LLM_", env_file=".env", extra="ignore", str_strip_whitespace=True
    )
    base_url: HttpUrl = HttpUrl("http://llm:8000")
    timeout: float = Field(default=60, gt=0, allow_inf_nan=False)
    model: str = Field(default="e-commerce-support", min_length=1)


@lru_cache
def get_llm_settings() -> LLMSettings:
    """Charge la configuration du fournisseur de support."""
    return LLMSettings()
