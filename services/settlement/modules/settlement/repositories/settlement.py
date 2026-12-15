from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.settlement import Funding, LedgerEntry, SettlementAccount, SettlementAttempt


class SettlementRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def account(self, bank: str) -> SettlementAccount:
        account = self.session.scalar(select(SettlementAccount).where(SettlementAccount.bank == bank))
        if account is None:
            account = SettlementAccount(bank=bank, balance=0)
            self.add(account)
        return account

    def balances(self, banks: list[str]) -> dict[str, int]:
        found = dict(self.session.execute(select(SettlementAccount.bank, SettlementAccount.balance).where(SettlementAccount.bank.in_(banks))).all())
        return {bank: found.get(bank, 0) for bank in banks}

    def accounts(self) -> list[SettlementAccount]:
        return list(self.session.scalars(select(SettlementAccount).order_by(SettlementAccount.bank)))

    def find_funding(self, request_id: UUID) -> Funding | None:
        return self.session.scalar(select(Funding).where(Funding.request_id == request_id))

    def entries(self, limit: int, offset: int) -> list[LedgerEntry]:
        return list(self.session.scalars(select(LedgerEntry).order_by(LedgerEntry.created_at.desc(), LedgerEntry.id).limit(limit).offset(offset)))

    def latest_attempt(self, batch_id: UUID) -> SettlementAttempt | None:
        query = select(SettlementAttempt).where(SettlementAttempt.batch_id == batch_id).order_by(SettlementAttempt.created_at.desc()).limit(1)
        return self.session.scalar(query)

    def attempts(self, batch_id: UUID | None, limit: int, offset: int) -> list[SettlementAttempt]:
        query = select(SettlementAttempt)
        if batch_id is not None:
            query = query.where(SettlementAttempt.batch_id == batch_id)
        return list(self.session.scalars(query.order_by(SettlementAttempt.created_at.desc(), SettlementAttempt.id).limit(limit).offset(offset)))

    def reconciliation_data(self) -> tuple[list, ...]:
        return tuple(list(self.session.scalars(select(model))) for model in [Funding, LedgerEntry, SettlementAccount, SettlementAttempt])

    def add(self, instance):
        self.session.add(instance)
        self.session.flush()
        return instance
