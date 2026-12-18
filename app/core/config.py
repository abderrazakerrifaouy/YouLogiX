from functools import lru_cache

from pydantic import Field, HttpUrl, SecretStr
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
