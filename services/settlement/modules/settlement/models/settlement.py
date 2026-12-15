from uuid import UUID

from sqlalchemy import JSON, BigInteger, CheckConstraint, ForeignKey, Index, String, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from services.settlement.common.base_model import BaseModel


class SettlementAccount(BaseModel):
    __tablename__ = "settlement_accounts"
    __table_args__ = (CheckConstraint("balance >= 0 AND balance <= 9000000000000000", name="ck_settlement_account_balance"),)
    bank: Mapped[str] = mapped_column(String(64), unique=True)
    balance: Mapped[int] = mapped_column(BigInteger, default=0)


class Funding(BaseModel):
    __tablename__ = "settlement_fundings"
    __table_args__ = (CheckConstraint("amount > 0 AND amount <= 999999999999", name="ck_settlement_funding_amount"),)
    request_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    bank: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)


class LedgerEntry(BaseModel):
    __tablename__ = "settlement_ledger_entries"
    __table_args__ = (
        UniqueConstraint("reference", "bank", name="uq_settlement_entry_reference_bank"),
        CheckConstraint("amount <> 0", name="ck_settlement_entry_amount"),
    )
    reference: Mapped[str] = mapped_column(String(64))
    bank: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)


class SettlementAttempt(BaseModel):
    # Mỗi lần thử quyết toán một kỳ: thành công hoặc bị từ chối kèm thiếu hụt; người/tiến trình thực hiện lưu ở created_by.
    __tablename__ = "settlement_attempts"
    __table_args__ = (
        CheckConstraint("outcome IN ('SETTLED','REJECTED')", name="ck_settlement_attempt_outcome"),
        CheckConstraint("trigger IN ('MANUAL','AUTO','LEGACY')", name="ck_settlement_attempt_trigger"),
        CheckConstraint("(outcome = 'SETTLED') = (reason IS NULL)", name="ck_settlement_attempt_reason"),
        Index("uq_settlement_attempt_settled", "batch_id", unique=True, postgresql_where=text("outcome = 'SETTLED'")),
    )
    batch_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("settlement_clearing_batches.id"), index=True)
    trigger: Mapped[str] = mapped_column(String(10))
    outcome: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(String(64))
    shortfalls: Mapped[list | None] = mapped_column(JSON)
