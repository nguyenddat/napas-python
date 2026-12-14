from functools import lru_cache
from pathlib import Path
from secrets import compare_digest
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAPAS_PARTICIPANTS_",
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    host: str = "127.0.0.1"
    port: int = Field(default=8001, ge=1, le=65535)
    admin_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    gateway_lookup_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    switching_lookup_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    settlement_lookup_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    key_delivery_secret: SecretStr | None = None
    allow_admin_key_export: bool = False
    openbao_url: str | None = None
    openbao_token_file: Path | None = None
    openbao_ca_file: Path | None = None
    member_origin: str = "http://localhost:3000"
    secure_cookies: bool = True

    @model_validator(mode="after")
    def validate_distinct_credentials(self) -> Self:
        # Mỗi bên gọi có credential riêng; không credential nào được trùng admin key hoặc trùng nhau.
        configured = [
            key.get_secret_value().encode()
            for key in [self.admin_key, self.gateway_lookup_key, self.switching_lookup_key, self.settlement_lookup_key]
            if key
        ]
        for index, value in enumerate(configured):
            if any(compare_digest(value, other) for other in configured[index + 1 :]):
                raise ValueError("Lookup credentials must differ from admin credential and from each other")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
