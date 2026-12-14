from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

type BankCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
type Money = Annotated[StrictInt, Field(gt=0, le=999_999_999_999)]


class ProcessReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    receipt_id: UUID
    local_demo_authorized: Literal[True]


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
    reason: str | None
    bank_reference: str | None
    clearing_sequence: int | None
    accepted_at: datetime | None
    created_at: datetime
    mode: Literal["LOCAL_DEMO"] = "LOCAL_DEMO"


class FeedItem(BaseModel):
    sequence: int
    payment_id: UUID
    receipt_id: UUID
    message_id: str
    source_bank: str
    destination_bank: str
    amount: int
    currency: Literal["VND"]
    accepted_at: datetime


class FeedTotal(BaseModel):
    count: int
    amount: int


class ClearingFeed(BaseModel):
    as_of: datetime
    high_watermark: int
    unresolved: dict[Literal["PROCESSING", "UNKNOWN"], FeedTotal]
    items: list[FeedItem]
    has_more: bool
    mode: Literal["LOCAL_DEMO"] = "LOCAL_DEMO"


class AccountInquiryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_bank: BankCode
    destination_bank: BankCode
    account_number: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{1,34}$")]


class AccountInquiryResult(BaseModel):
    inquiry_id: UUID
    source_bank: str
    destination_bank: str
    account_number: str
    status: Literal["FOUND", "NOT_FOUND"]
    account_name: str | None
