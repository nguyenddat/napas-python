from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

type BankCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
type Money = Annotated[StrictInt, Field(gt=0, le=999_999_999_999)]


class FundingCreate(BaseModel):
    # Mã nạp tiền lấy từ header Idempotency-Key, không nhận trong body.
    model_config = ConfigDict(extra="forbid")
    bank: BankCode
    amount: Money


class FundingRequest(FundingCreate):
    request_id: UUID
