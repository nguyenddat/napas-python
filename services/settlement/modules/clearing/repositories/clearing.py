from datetime import date
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from services.settlement.common.http_errors import failure

from ..models.clearing import ClearingBatch, ClearingItem
from ..schemas.clearing import FeedItem


class ClearingRepository:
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
        query = select(ClearingBatch).order_by(ClearingBatch.cutoff_at.desc(), ClearingBatch.id).limit(limit).offset(offset)
        return list(self.session.scalars(query))

    def settlement_queue(self, limit: int) -> list[ClearingBatch]:
        # Hàng đợi quyết toán FIFO theo ngày làm việc và số phiên; phần tử đầu là kỳ duy nhất được phép quyết toán.
        query = select(ClearingBatch).where(ClearingBatch.state == "CLEARED").order_by(ClearingBatch.business_date, ClearingBatch.cycle_number)
        return list(self.session.scalars(query.limit(limit)))

    def settlement_queue_size(self) -> int:
        return self.session.scalar(select(func.count()).select_from(ClearingBatch).where(ClearingBatch.state == "CLEARED")) or 0

    def member_batches(self, bank: str, limit: int, offset: int) -> list[ClearingBatch]:
        involved = select(ClearingItem.batch_id).where(or_(ClearingItem.source_bank == bank, ClearingItem.destination_bank == bank))
        query = (
            select(ClearingBatch)
            .where(ClearingBatch.id.in_(involved))
            .order_by(ClearingBatch.cutoff_at.desc(), ClearingBatch.id)
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(query))

    def batch_items(self, batch_id: UUID, bank: str | None = None) -> list[ClearingItem]:
        query = select(ClearingItem).where(ClearingItem.batch_id == batch_id)
        if bank is not None:
            query = query.where(or_(ClearingItem.source_bank == bank, ClearingItem.destination_bank == bank))
        return list(self.session.scalars(query.order_by(ClearingItem.sequence)))

    def find_item(self, payment_id: UUID) -> ClearingItem | None:
        return self.session.scalar(select(ClearingItem).where(ClearingItem.payment_id == payment_id))

    def last_sequence(self) -> int:
        return self.session.scalar(select(func.max(ClearingItem.sequence))) or 0

    def import_items(self, items: list[FeedItem]) -> int:
        # Feed có thể được kéo lặp hoặc song song; bản đã có phải khớp tuyệt đối, khác nội dung là lỗi đối soát.
        if not items:
            return 0
        sequences = [item.sequence for item in items]
        payment_ids = [item.payment_id for item in items]
        existing = list(
            self.session.scalars(select(ClearingItem).where(or_(ClearingItem.sequence.in_(sequences), ClearingItem.payment_id.in_(payment_ids))))
        )
        by_payment = {item.payment_id: item for item in existing}
        by_sequence = {item.sequence: item for item in existing}
        created = 0
        for item in items:
            stored = by_payment.get(item.payment_id) or by_sequence.get(item.sequence)
            if stored is not None:
                if (stored.payment_id, stored.sequence, stored.source_bank, stored.destination_bank, stored.amount) != (
                    item.payment_id,
                    item.sequence,
                    item.source_bank,
                    item.destination_bank,
                    item.amount,
                ):
                    raise failure(409, "CLEARING_FEED_CONFLICT", "Feed switching khác bản đã nhận; dừng chốt để đối soát.")
                continue
            self.session.add(ClearingItem(**item.model_dump()))
            created += 1
        self.session.flush()
        return created

    def pending(self, watermark: int) -> list[ClearingItem]:
        query = select(ClearingItem).where(ClearingItem.batch_id.is_(None), ClearingItem.sequence <= watermark).order_by(ClearingItem.sequence)
        return list(self.session.scalars(query))

    def next_cycle(self, business_date: date) -> int:
        return (self.session.scalar(select(func.max(ClearingBatch.cycle_number)).where(ClearingBatch.business_date == business_date)) or 0) + 1

    def add(self, instance):
        self.session.add(instance)
        self.session.flush()
        return instance
