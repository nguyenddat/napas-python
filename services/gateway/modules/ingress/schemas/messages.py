from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from services.gateway.common.type_formatters import TrimmedString


class IngressHeaders(BaseModel):
    x_participant_id: TrimmedString = Field(max_length=64, pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")
    x_nonce: TrimmedString = Field(max_length=128)
    x_timestamp: int = Field(gt=0, le=9_223_372_036_854_775_807)
    x_signature: TrimmedString | None = Field(default=None, max_length=8192)
    # Header Idempotency-Key; API ghi bắt buộc, route chuẩn hóa trước khi xác thực chữ ký.
    idempotency_key: TrimmedString | None = Field(default=None, max_length=80)


class IngressReceiptResult(BaseModel):
    receipt_id: UUID
    message_id: str
    status: Literal["RECEIVED"] = "RECEIVED"
    message_type: Literal["pacs.008.001.08"] = "pacs.008.001.08"
    verification_status: Literal["PENDING"] = "PENDING"
