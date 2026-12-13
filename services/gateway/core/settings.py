from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

base_directory = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAPAS_",
        env_file=base_directory / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="napas-gateway", min_length=1)
    environment: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8000, ge=1, le=65535)
    ingress_max_body_bytes: int = Field(default=1_048_576, ge=1)
    internal_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    local_signed_ingress: bool = True
    participants_url: str = "http://127.0.0.1:8001"
    participants_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    switching_url: str = "http://127.0.0.1:8002"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
