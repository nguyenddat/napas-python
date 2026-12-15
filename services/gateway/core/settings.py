from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

base_directory = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAPAS_",
        env_file=base_directory / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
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
    participants_url: AnyHttpUrl | None = None
    participants_lookup_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    participants_timeout_seconds: float = Field(default=3, gt=0, le=10)
    # Hạn kết nối mỗi lượt, nằm trong deadline tổng; ngắn để chuyển sang backend khác khi pod/node không phản hồi SYN.
    participants_connect_timeout_seconds: float = Field(default=0.5, gt=0, le=10)
    participants_allow_private_http: bool = False
    switching_url: str = "http://127.0.0.1:8002"
    # Service settlement trả trạng thái bù trừ và báo cáo bù trừ thành viên; khóa khớp NAPAS_SETTLEMENT_GATEWAY_KEY.
    settlement_url: str = "http://127.0.0.1:8003"
    settlement_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)

    @field_validator("participants_url")
    @classmethod
    def validate_participants_url(cls, value: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if value is not None:
            if value.username or value.password or value.query or value.fragment or value.path not in {None, "/"}:
                raise ValueError("Invalid participants endpoint")
        return value

    @model_validator(mode="after")
    def require_https_outside_loopback(self) -> Self:
        # Mạng Docker dev nội bộ chỉ được dùng HTTP khi opt-in rõ ràng; mặc định ngoài loopback bắt buộc HTTPS.
        value = self.participants_url
        if value is not None and value.scheme != "https" and value.host not in {"127.0.0.1", "localhost", "[::1]"}:
            if not self.participants_allow_private_http:
                raise ValueError("Participants endpoint requires HTTPS outside loopback")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
