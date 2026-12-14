from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, StringConstraints

type BankCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
type Money = Annotated[StrictInt, Field(gt=0, le=999_999_999_999)]
type Count = Annotated[StrictInt, Field(ge=0)]


class CutoffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class FeedItem(BaseModel):
    sequence: Annotated[StrictInt, Field(ge=1)]
    payment_id: UUID
    receipt_id: UUID
    message_id: str = Field(min_length=1, max_length=35)
    source_bank: BankCode
    destination_bank: BankCode
    amount: Money
    currency: Literal["VND"]
    accepted_at: AwareDatetime


class FeedTotal(BaseModel):
    count: Count
    amount: Count


class FeedPage(BaseModel):
    as_of: AwareDatetime
    high_watermark: Count
    unresolved: dict[Literal["PROCESSING", "UNKNOWN"], FeedTotal]
    items: list[FeedItem]
    has_more: bool


class FeedSnapshot(BaseModel):
    as_of: datetime
    high_watermark: int
    unresolved: dict[str, FeedTotal]
    items: list[FeedItem]
