from datetime import date
from uuid import UUID

from sqlalchemy import JSON, BigInteger, CheckConstraint, Date, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from services.switching.common.base_model import BaseModel


class ClearingBatch(BaseModel):
    __tablename__ = "switch_clearing_batches"
    __table_args__ = (CheckConstraint("state IN ('CLEARED','SETTLED_LOCAL')", name="ck_switch_batch_state"),)
    request_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    business_date: Mapped[date] = mapped_column(Date)
    state: Mapped[str] = mapped_column(String(20), default="CLEARED")
    positions: Mapped[dict] = mapped_column(JSON)
    settlement_reference: Mapped[str | None] = mapped_column(String(64))


class Payment(BaseModel):
    __tablename__ = "switch_payments"
    __table_args__ = (
        UniqueConstraint("source_bank", "message_id", name="uq_switch_payment_source_message"),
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
    batch_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("switch_clearing_batches.id"))


class SettlementAccount(BaseModel):
    __tablename__ = "switch_settlement_accounts"
    __table_args__ = (CheckConstraint("balance >= 0 AND balance <= 9000000000000000", name="ck_switch_account_balance"),)
    bank: Mapped[str] = mapped_column(String(64), unique=True)
    balance: Mapped[int] = mapped_column(BigInteger, default=0)


class Funding(BaseModel):
    __tablename__ = "switch_fundings"
    __table_args__ = (CheckConstraint("amount > 0 AND amount <= 999999999999", name="ck_switch_funding_amount"),)
    request_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    bank: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)


class LedgerEntry(BaseModel):
    __tablename__ = "switch_ledger_entries"
    __table_args__ = (
        UniqueConstraint("reference", "bank", name="uq_switch_entry_reference_bank"),
        CheckConstraint("amount <> 0", name="ck_switch_entry_amount"),
    )
    reference: Mapped[str] = mapped_column(String(64))
    bank: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)
