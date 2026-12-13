from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..exceptions import failure
from ..models.payments import ClearingBatch, Funding, LedgerEntry, Payment, SettlementAccount


class SettlementRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_batch(self, identifier: UUID) -> ClearingBatch:
        batch = self.session.get(ClearingBatch, identifier)
        if batch is None:
            raise failure(404, "BATCH_NOT_FOUND", "Không tìm thấy kỳ bù trừ.")
        return batch

    def find_batch(self, request_id: UUID) -> ClearingBatch | None:
        return self.session.scalar(select(ClearingBatch).where(ClearingBatch.request_id == request_id))

    def batches(self, limit: int, offset: int) -> list[ClearingBatch]:
        return list(
            self.session.scalars(select(ClearingBatch).order_by(ClearingBatch.created_at.desc(), ClearingBatch.id).limit(limit).offset(offset))
        )

    def eligible(self) -> list[Payment]:
        return list(
            self.session.scalars(
                select(Payment)
                .where(Payment.processing_state == "ACCEPTED", Payment.batch_id.is_(None))
                .order_by(Payment.created_at, Payment.id)
                .limit(1000)
            )
        )

    def batch_payments(self, batch_id: UUID) -> list[Payment]:
        return list(self.session.scalars(select(Payment).where(Payment.batch_id == batch_id).order_by(Payment.id)))

    def account(self, bank: str) -> SettlementAccount:
        account = self.session.scalar(select(SettlementAccount).where(SettlementAccount.bank == bank))
        if account is None:
            account = SettlementAccount(bank=bank, balance=0)
            self.add(account)
        return account

    def accounts(self) -> list[SettlementAccount]:
        return list(self.session.scalars(select(SettlementAccount).order_by(SettlementAccount.bank)))

    def find_funding(self, request_id: UUID) -> Funding | None:
        return self.session.scalar(select(Funding).where(Funding.request_id == request_id))

    def entries(self, limit: int, offset: int) -> list[LedgerEntry]:
        return list(self.session.scalars(select(LedgerEntry).order_by(LedgerEntry.created_at.desc(), LedgerEntry.id).limit(limit).offset(offset)))

    def reconciliation_data(self) -> tuple[list, ...]:
        return tuple(list(self.session.scalars(select(model))) for model in [Funding, ClearingBatch, LedgerEntry, SettlementAccount])

    def add(self, instance):
        self.session.add(instance)
        self.session.flush()
        return instance
