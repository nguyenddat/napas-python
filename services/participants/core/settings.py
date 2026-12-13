from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAPAS_PARTICIPANTS_",
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = Field(default=8001, ge=1, le=65535)
    admin_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    key_delivery_secret: SecretStr | None = None
    allow_admin_key_export: bool = False
    openbao_url: str | None = None
    openbao_token_file: Path | None = None
    openbao_ca_file: Path | None = None
    member_origin: str = "http://localhost:3000"
    secure_cookies: bool = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
