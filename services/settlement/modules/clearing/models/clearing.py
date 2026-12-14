from datetime import date, datetime
from uuid import UUID

from sqlalchemy import JSON, BigInteger, CheckConstraint, Date, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from services.settlement.common.base_model import BaseModel
from services.settlement.common.type_formatters import UTCDateTime


class ClearingBatch(BaseModel):
    __tablename__ = "settlement_clearing_batches"
    __table_args__ = (
        UniqueConstraint("business_date", "cycle_number", name="uq_settlement_batch_cycle"),
        CheckConstraint("state IN ('CLEARED','SETTLED_LOCAL')", name="ck_settlement_batch_state"),
        CheckConstraint("cutoff_trigger IN ('MANUAL','AUTO','LEGACY')", name="ck_settlement_batch_trigger"),
        CheckConstraint("cycle_number > 0 AND transaction_count > 0 AND gross_amount > 0", name="ck_settlement_batch_totals"),
    )
    request_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    business_date: Mapped[date] = mapped_column(Date)
    cycle_number: Mapped[int] = mapped_column(Integer)
    cutoff_at: Mapped[datetime] = mapped_column(UTCDateTime())
    cutoff_trigger: Mapped[str] = mapped_column(String(10))
    feed_watermark: Mapped[int] = mapped_column(BigInteger)
    state: Mapped[str] = mapped_column(String(20), default="CLEARED")
    transaction_count: Mapped[int] = mapped_column(Integer)
    gross_amount: Mapped[int] = mapped_column(BigInteger)
    positions: Mapped[dict] = mapped_column(JSON)
    obligations: Mapped[dict] = mapped_column(JSON)
    carry_over: Mapped[dict | None] = mapped_column(JSON)
    settlement_reference: Mapped[str | None] = mapped_column(String(64))


class ClearingItem(BaseModel):
    __tablename__ = "settlement_clearing_items"
    __table_args__ = (
        CheckConstraint("amount > 0 AND amount <= 999999999999", name="ck_settlement_item_amount"),
        CheckConstraint("currency = 'VND'", name="ck_settlement_item_currency"),
    )
    sequence: Mapped[int] = mapped_column(BigInteger, unique=True)
    payment_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    receipt_id: Mapped[UUID] = mapped_column(Uuid)
    message_id: Mapped[str] = mapped_column(String(35))
    source_bank: Mapped[str] = mapped_column(String(64))
    destination_bank: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    accepted_at: Mapped[datetime] = mapped_column(UTCDateTime())
    batch_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("settlement_clearing_batches.id"), index=True)
