from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DIRECTORY = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BANK_DEMO_", env_file=DIRECTORY / ".env", env_file_encoding="utf-8", extra="ignore")

    database_path: Path = DIRECTORY / "demo.db"
    gateway_url: str = "http://127.0.0.1:8000"
    gateway_timeout: float = Field(default=5, gt=0, le=60)
    host: str = "127.0.0.1"
    port: int = Field(default=8010, ge=1, le=65535)
    secure_cookie: bool = False
    switch_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    signing_key_files: dict[str, Path] = Field(default_factory=dict)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
