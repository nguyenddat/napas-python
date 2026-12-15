from functools import lru_cache
from pathlib import Path
from secrets import compare_digest
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAPAS_SETTLEMENT_",
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )
    host: str = "127.0.0.1"
    port: int = Field(default=8003, ge=1, le=65535)
    local_demo_enabled: bool = False
    admin_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    operator_origin: str = "http://127.0.0.1:3000"
    # Switching vừa là nguồn feed giao dịch ACCEPTED, vừa xác minh phiên operator; khóa feed khớp NAPAS_SWITCHING_SETTLEMENT_KEY.
    switching_url: str = "http://127.0.0.1:8002"
    switching_feed_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    # Gateway gọi báo cáo bù trừ thành viên và trạng thái bù trừ của payment bằng khóa riêng này.
    gateway_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    participants_url: str = "http://127.0.0.1:8001"
    participants_lookup_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    timeout: float = Field(default=5, gt=0, le=60)
    # Chốt phiên tự động là opt-in; mỗi khoảng thời gian là một phiên có mã yêu cầu xác định.
    auto_cutoff_enabled: bool = False
    auto_cutoff_interval: int = Field(default=300, ge=30, le=86400)
    # Quyết toán tự động là opt-in; mỗi chu kỳ xả hàng đợi FIFO tới khi hết kỳ hoặc kỳ đầu thiếu nguồn.
    auto_settle_enabled: bool = False
    auto_settle_interval: int = Field(default=60, ge=5, le=86400)

    @model_validator(mode="after")
    def distinct_credentials(self) -> Self:
        configured = [
            key.get_secret_value().encode()
            for key in [self.admin_key, self.switching_feed_key, self.gateway_key, self.participants_lookup_key]
            if key
        ]
        for index, value in enumerate(configured):
            if any(compare_digest(value, other) for other in configured[index + 1 :]):
                raise ValueError("Các khóa settlement phải khác nhau.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
