from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DIRECTORY = Path(__file__).resolve().parent
BANK_CODE_PATTERN = r"^[A-Z0-9][A-Z0-9_-]{0,63}$"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BANK_DEMO_", env_file=DIRECTORY / ".env", env_file_encoding="utf-8", extra="ignore")

    # Mỗi tiến trình là đúng một ngân hàng thành viên, có kho dữ liệu và khóa ký riêng.
    bank_code: str = Field(default="BANK_A", pattern=BANK_CODE_PATTERN)
    bank_name: str = Field(default="Ngân hàng mô phỏng A", min_length=1, max_length=140)
    counterparty_banks: list[str] = Field(default_factory=lambda: ["BANK_A", "BANK_B"])
    database_path: Path = DIRECTORY / "demo.db"
    gateway_url: str = "http://127.0.0.1:8000"
    gateway_timeout: float = Field(default=5, gt=0, le=60)
    host: str = "127.0.0.1"
    port: int = Field(default=8010, ge=1, le=65535)
    secure_cookie: bool = False
    switch_key: SecretStr | None = Field(default=None, min_length=32, max_length=512)
    signing_key_file: Path | None = None
    reconcile_interval: float = Field(default=3, gt=0, le=300)
    # Chỉ để kiểm thử mất phản hồi: ghi có xong (đã commit) mới chờ trước khi trả lời switching. Mặc định 0 là tắt.
    fault_credit_response_delay: float = Field(default=0, ge=0, le=60)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
