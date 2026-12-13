from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

type BankCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
type Money = Annotated[StrictInt, Field(gt=0, le=999_999_999_999)]


class ProcessReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    receipt_id: UUID
    local_demo_authorized: Literal[True]


class BatchCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    business_date: date


class FundingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    bank: BankCode
    amount: Money


class Instruction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str = Field(min_length=1, max_length=35)
    source_bank: BankCode
    source_number: str = Field(min_length=1, max_length=34)
    destination_bank: BankCode
    destination_number: str = Field(min_length=1, max_length=34)
    amount: Money
    currency: Literal["VND"]
    memo: str = Field(max_length=140)
    debtor_name: str = Field(default="", max_length=140)


class PaymentResult(BaseModel):
    id: UUID
    receipt_id: UUID
    message_id: str
    source_bank: str
    destination_bank: str
    amount: int
    currency: Literal["VND"]
    processing_state: Literal["PROCESSING", "ACCEPTED", "REJECTED", "UNKNOWN"]
    settlement_state: Literal["NOT_ELIGIBLE", "PENDING", "BATCHED", "SETTLED_LOCAL"]
    reason: str | None
    bank_reference: str | None
    batch_id: UUID | None
    created_at: datetime
    mode: Literal["LOCAL_DEMO"] = "LOCAL_DEMO"
