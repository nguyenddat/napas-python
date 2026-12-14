from services.switching.common.type_formatters import utc_now

from ..repositories.payments import PaymentRepository, transaction
from ..schemas.payments import ClearingFeed, FeedItem, FeedTotal


def feed(after: int, until: int | None, limit: int) -> ClearingFeed:
    # 1. Chụp watermark và số giao dịch chưa có kết quả cuối trong cùng snapshot đọc.
    with transaction() as session:
        repository = PaymentRepository(session)
        watermark = repository.clearing_watermark()
        if until is not None:
            watermark = min(watermark, until)
        unresolved = {state: FeedTotal(**total) for state, total in repository.unresolved().items()}

        # 2. Trả giao dịch ACCEPTED theo sequence tăng dần trong (after, watermark]; không trả REJECTED/UNKNOWN.
        payments = repository.clearing_feed(after, watermark, limit + 1)
        items = [
            FeedItem(
                sequence=payment.clearing_sequence,
                payment_id=payment.id,
                receipt_id=payment.receipt_id,
                message_id=payment.message_id,
                source_bank=payment.source_bank,
                destination_bank=payment.destination_bank,
                amount=payment.amount,
                currency=payment.currency,
                accepted_at=payment.accepted_at,
            )
            for payment in payments[:limit]
        ]
        return ClearingFeed(as_of=utc_now(), high_watermark=watermark, unresolved=unresolved, items=items, has_more=len(payments) > limit)
