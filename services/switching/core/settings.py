import re
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, field_validator, model_validator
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
    # Thời gian chờ khi outbox rỗng hoặc lỗi; còn việc thì worker claim liên tục.
    handoff_worker_idle_seconds: float = Field(default=1, gt=0, le=30)
    # Số luồng claim song song trong một tiến trình worker; mỗi luồng giữ lease riêng, tối đa bằng pool DB mặc định.
    handoff_worker_concurrency: int = Field(default=1, ge=1, le=16)
    admin_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    operator_username: str | None = Field(default=None, min_length=1, max_length=64)
    operator_password_hash: SecretStr | None = None
    operator_origin: str = "http://127.0.0.1:3000"
    secure_cookies: bool = True
    gateway_url: str = "http://127.0.0.1:8000"
    gateway_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    # Khóa riêng cho service settlement kéo feed giao dịch ACCEPTED; khác khóa gateway/admin.
    settlement_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    participants_url: str = "http://127.0.0.1:8001"
    participants_lookup_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    # Danh bạ kết nối tới từng ngân hàng thành viên: mã ngân hàng -> base URL adapter nhận lệnh và khóa riêng của ngân hàng đó.
    bank_endpoints: dict[str, str] = Field(default_factory=dict)
    bank_keys: dict[str, SecretStr] = Field(default_factory=dict)
    timeout: float = Field(default=5, gt=0, le=60)
    aml_max_amount: int = Field(default=0, ge=0, le=999_999_999_999)
    aml_max_transactions: int = Field(default=0, ge=0)
    aml_window_seconds: int = Field(default=60, gt=0, le=86400)

    @field_validator("operator_password_hash")
    @classmethod
    def valid_password_hash(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and re.fullmatch(r"[0-9a-f]{32}:[0-9a-f]{128}", value.get_secret_value()) is None:
            raise ValueError("Hash mật khẩu vận hành phải có dạng scrypt salt:digest.")
        return value

    @model_validator(mode="after")
    def validate_bank_directory(self) -> Self:
        for code, url in self.bank_endpoints.items():
            if re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", code) is None or not url.startswith(("http://", "https://")):
                raise ValueError("Danh bạ ngân hàng cần mã hợp lệ và URL http(s).")
            key = self.bank_keys.get(code)
            if key is None or not 32 <= len(key.get_secret_value()) <= 512:
                raise ValueError("Mỗi ngân hàng trong danh bạ cần khóa riêng 32-512 ký tự.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
