from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, String, UniqueConstraint, Uuid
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

