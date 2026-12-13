import re
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAPAS_SWITCHING_",
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )
    host: str = "127.0.0.1"
    port: int = Field(default=8002, ge=1, le=65535)
    local_demo_enabled: bool = False
    require_signed_ingress: bool = True
    handoff_worker_enabled: bool = False
    admin_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    operator_username: str | None = Field(default=None, min_length=1, max_length=64)
    operator_password_hash: SecretStr | None = None
    operator_origin: str = "http://127.0.0.1:3000"
    secure_cookies: bool = True
    gateway_url: str = "http://127.0.0.1:8000"
    gateway_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    participants_url: str = "http://127.0.0.1:8001"
    participants_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    bank_demo_url: str = "http://127.0.0.1:8010"
    bank_demo_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    timeout: float = Field(default=5, gt=0, le=60)

    @field_validator("operator_password_hash")
    @classmethod
    def valid_password_hash(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and re.fullmatch(r"[0-9a-f]{32}:[0-9a-f]{128}", value.get_secret_value()) is None:
            raise ValueError("Hash mật khẩu vận hành phải có dạng scrypt salt:digest.")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
