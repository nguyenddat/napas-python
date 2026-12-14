from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, BigInteger, CheckConstraint, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from services.switching.common.base_model import BaseModel
from services.switching.common.type_formatters import UTCDateTime


class Payment(BaseModel):
    __tablename__ = "switch_payments"
    __table_args__ = (
        UniqueConstraint("source_bank", "message_id", name="uq_switch_payment_source_message"),
        Index("ix_switch_payments_clearing_sequence", "clearing_sequence", unique=True),
        CheckConstraint("amount > 0 AND amount <= 999999999999", name="ck_switch_payment_amount"),
        CheckConstraint("currency = 'VND'", name="ck_switch_payment_currency"),
        CheckConstraint("processing_state IN ('PROCESSING','ACCEPTED','REJECTED','UNKNOWN')", name="ck_switch_payment_state"),
    )
    receipt_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    message_id: Mapped[str] = mapped_column(String(35))
    source_bank: Mapped[str] = mapped_column(String(64))
    destination_bank: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    fingerprint: Mapped[str] = mapped_column(String(64))
    instruction: Mapped[dict] = mapped_column(JSON)
    processing_state: Mapped[str] = mapped_column(String(16), default="PROCESSING")
    reason: Mapped[str | None] = mapped_column(String(64))
    bank_reference: Mapped[str | None] = mapped_column(String(64))
    # Thứ tự tăng dần khi giao dịch chuyển ACCEPTED; service settlement kéo feed theo con trỏ này.
    clearing_sequence: Mapped[int | None] = mapped_column(BigInteger)
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
