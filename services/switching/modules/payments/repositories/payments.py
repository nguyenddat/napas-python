from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from database.session import get_engine
from database.transactions import begin_read, begin_write
from services.switching.common.type_formatters import utc_now

from ..exceptions import failure
from ..models.payments import Payment


@contextmanager
def transaction(*, write: bool = False, lock: str = "switching") -> Iterator[Session]:
    # Transaction ghi khóa theo phạm vi hẹp do bên gọi chọn (một lệnh, một payment, operator); mặc định khóa toàn switching.
    with Session(get_engine(), expire_on_commit=False) as session:
        try:
            if write:
                begin_write(session, lock)
            else:
                begin_read(session)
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

    def count_admitted(self, source_bank: str, source_number: str, window_seconds: int) -> int:
        begin_write(self.session, f"switching:aml:{source_bank}:{source_number}")
        since = utc_now() - timedelta(seconds=window_seconds)
        return (
            self.session.scalar(
                select(func.count())
                .select_from(Payment)
                .where(
                    Payment.source_bank == source_bank,
                    Payment.instruction["source_number"].as_string() == source_number,
                    Payment.created_at >= since,
                    or_(Payment.processing_state != "REJECTED", Payment.bank_reference.is_not(None)),
                )
            )
            or 0
        )

    def next_clearing_sequence(self) -> int:
        # Khóa riêng giữ tới commit: các transaction gán sequence chạy tuần tự nên thứ tự commit trùng thứ tự sequence,
        # feed không thấy sequence lớn hơn trước khi sequence nhỏ hơn đã commit. READ COMMITTED: MAX đọc sau khi có khóa.
        begin_write(self.session, "switching:clearing-sequence")
        return (self.session.scalar(select(func.max(Payment.clearing_sequence))) or 0) + 1

    def clearing_watermark(self) -> int:
        return self.session.scalar(select(func.max(Payment.clearing_sequence))) or 0

    def clearing_feed(self, after: int, until: int, limit: int) -> "list[Payment]":
        return list(
            self.session.scalars(
                select(Payment)
                .where(Payment.clearing_sequence > after, Payment.clearing_sequence <= until)
                .order_by(Payment.clearing_sequence)
                .limit(limit)
            )
        )

    def unresolved(self) -> dict[str, dict[str, int]]:
        rows = self.session.execute(
            select(Payment.processing_state, func.count(), func.coalesce(func.sum(Payment.amount), 0))
            .where(Payment.processing_state.in_(["PROCESSING", "UNKNOWN"]))
            .group_by(Payment.processing_state)
        ).all()
        totals = {state: {"count": 0, "amount": 0} for state in ["PROCESSING", "UNKNOWN"]}
        for state, count, amount in rows:
            totals[state] = {"count": count, "amount": int(amount)}
        return totals
