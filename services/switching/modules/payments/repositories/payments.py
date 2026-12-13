from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from database.session import get_engine

from ..exceptions import failure
from ..models.payments import Payment


@contextmanager
def transaction(*, write: bool = False) -> Iterator[Session]:
    engine = get_engine()
    if engine.dialect.name != "sqlite":
        raise failure(503, "LOCAL_DATABASE_UNSUPPORTED", "Demo switching chỉ hỗ trợ SQLite local; chưa kiểm chứng DBMS khác.")
    with Session(engine, expire_on_commit=False) as session:
        try:
            session.execute(text("BEGIN IMMEDIATE" if write else "BEGIN"))
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise


class PaymentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, identifier: UUID) -> Payment:
        payment = self.session.get(Payment, identifier)
        if payment is None:
            raise failure(404, "PAYMENT_NOT_FOUND", "Không tìm thấy giao dịch.")
        return payment

    def find(self, receipt_id: UUID, source_bank: str | None = None, message_id: str | None = None) -> Payment | None:
        match = Payment.receipt_id == receipt_id
        if source_bank is not None:
            match = or_(match, (Payment.source_bank == source_bank) & (Payment.message_id == message_id))
        return self.session.scalar(select(Payment).where(match))

    def list(self, limit: int, offset: int) -> list[Payment]:
        return list(self.session.scalars(select(Payment).order_by(Payment.created_at.desc(), Payment.id).limit(limit).offset(offset)))

    def add(self, payment: Payment) -> Payment:
        self.session.add(payment)
        self.session.flush()
        return payment
