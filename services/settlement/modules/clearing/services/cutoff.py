from datetime import timedelta, timezone
from uuid import UUID

from services.settlement.common.http_errors import failure
from services.settlement.common.transactions import transaction

from ..models.clearing import ClearingBatch, ClearingItem
from ..repositories.clearing import ClearingRepository
from ..schemas.clearing import CutoffRequest
from . import feed

BATCH_LIMIT = 1000
BALANCE_LIMIT = 9_000_000_000_000_000
# Việt Nam không dùng giờ mùa hè; ngày làm việc tính theo UTC+7 tại thời điểm chốt, chưa áp lịch nghỉ thực tế.
BUSINESS_TIMEZONE = timezone(timedelta(hours=7), "ICT")


def summarize(items: list[ClearingItem]) -> tuple[dict[str, int], dict[str, dict[str, int]], int]:
    obligations: dict[str, dict[str, int]] = {}
    for item in items:
        for bank in [item.source_bank, item.destination_bank]:
            obligations.setdefault(bank, {"payable": 0, "receivable": 0, "net": 0, "sent_count": 0, "received_count": 0})
        obligations[item.source_bank]["payable"] += item.amount
        obligations[item.source_bank]["sent_count"] += 1
        obligations[item.destination_bank]["receivable"] += item.amount
        obligations[item.destination_bank]["received_count"] += 1
    for obligation in obligations.values():
        obligation["net"] = obligation["receivable"] - obligation["payable"]
    positions = {bank: obligation["net"] for bank, obligation in sorted(obligations.items())}
    return positions, dict(sorted(obligations.items())), sum(item.amount for item in items)


def verify(positions: dict[str, int], obligations: dict[str, dict[str, int]], gross: int) -> None:
    # Bù trừ ròng đa phương là tổng bằng không; tổng phải trả và phải nhận đều bằng tổng giá trị gộp của kỳ.
    if (
        sum(positions.values()) != 0
        or sum(item["payable"] for item in obligations.values()) != gross
        or sum(item["receivable"] for item in obligations.values()) != gross
        or any(abs(value) > BALANCE_LIMIT for value in positions.values())
    ):
        raise failure(409, "NETTING_INVARIANT_FAILED", "Vị thế không cân bằng hoặc vượt giới hạn local.")


def batch_result(batch: ClearingBatch, items: list[ClearingItem] | None = None) -> dict:
    result = {
        "id": str(batch.id),
        "request_id": str(batch.request_id),
        "business_date": batch.business_date.isoformat(),
        "cycle_number": batch.cycle_number,
        "cutoff_at": batch.cutoff_at.isoformat(),
        "cutoff_trigger": batch.cutoff_trigger,
        "feed_watermark": batch.feed_watermark,
        "currency": "VND",
        "state": batch.state,
        "transaction_count": batch.transaction_count,
        "gross_amount": batch.gross_amount,
        "positions": batch.positions,
        "obligations": batch.obligations,
        "carry_over": batch.carry_over,
        "settlement_reference": batch.settlement_reference,
        "mode": "LOCAL_DEMO",
    }
    if items is not None:
        result["payment_ids"] = [str(item.payment_id) for item in items]
    return result


def total(items: list[ClearingItem]) -> dict[str, int]:
    return {"count": len(items), "amount": sum(item.amount for item in items)}


def create_batch(data: CutoffRequest, trigger: str = "MANUAL") -> dict:
    # 1. Retry cùng mã yêu cầu trả kỳ đã chốt, không kéo feed lại.
    with transaction() as session:
        repository = ClearingRepository(session)
        existing = repository.find_batch(data.request_id)
        if existing:
            return batch_result(existing, repository.batch_items(existing.id))
        after = repository.last_sequence()

    # 2. Chụp điểm chốt từ switching và kéo đủ giao dịch ACCEPTED tới watermark; lỗi kết nối thì không chốt kỳ thiếu dữ liệu.
    snapshot = feed.pull(after)

    # 3. Lưu bản sao giao dịch nhận từ feed trong transaction riêng; kỳ không có lệnh vẫn giữ dữ liệu đã kéo.
    with transaction(write=True) as session:
        ClearingRepository(session).import_items(snapshot.items)

    # 4. Khóa ghi, chọn tối đa 1000 lệnh chưa vào kỳ có sequence <= watermark; phần còn lại và lệnh chưa có kết quả chuyển kỳ sau.
    with transaction(write=True) as session:
        repository = ClearingRepository(session)
        existing = repository.find_batch(data.request_id)
        if existing:
            return batch_result(existing, repository.batch_items(existing.id))
        pending = repository.pending(snapshot.high_watermark)
        selected, remaining = pending[:BATCH_LIMIT], pending[BATCH_LIMIT:]
        if not selected:
            raise failure(409, "NO_ELIGIBLE_PAYMENTS", "Không có giao dịch ACCEPTED mới trước điểm chốt.")

        # 5. Tính nghĩa vụ phải trả/phải nhận và vị thế ròng, kiểm tra cân bằng trước khi gắn giao dịch vào kỳ.
        positions, obligations, gross = summarize(selected)
        verify(positions, obligations, gross)
        business_date = snapshot.as_of.astimezone(BUSINESS_TIMEZONE).date()
        batch = repository.add(
            ClearingBatch(
                request_id=data.request_id,
                business_date=business_date,
                cycle_number=repository.next_cycle(business_date),
                cutoff_at=snapshot.as_of,
                cutoff_trigger=trigger,
                feed_watermark=snapshot.high_watermark,
                transaction_count=len(selected),
                gross_amount=gross,
                positions=positions,
                obligations=obligations,
                carry_over={
                    "processing": snapshot.unresolved["PROCESSING"].model_dump(),
                    "unknown": snapshot.unresolved["UNKNOWN"].model_dump(),
                    "accepted_remaining": total(remaining),
                },
            )
        )
        for item in selected:
            item.batch_id = batch.id
        session.flush()
        return batch_result(batch, selected)


def get_batch(identifier: UUID) -> dict:
    with transaction() as session:
        repository = ClearingRepository(session)
        batch = repository.get_batch(identifier)
        return batch_result(batch, repository.batch_items(batch.id))


def list_batches(limit: int, offset: int) -> list[dict]:
    with transaction() as session:
        return [batch_result(batch) for batch in ClearingRepository(session).batches(limit, offset)]


def payment_state(payment_id: UUID) -> dict:
    # Trạng thái bù trừ của một payment ACCEPTED: chưa nhận từ feed hoặc chưa vào kỳ đều là PENDING.
    with transaction() as session:
        repository = ClearingRepository(session)
        item = repository.find_item(payment_id)
        if item is None:
            raise failure(404, "CLEARING_ITEM_NOT_FOUND", "Settlement chưa nhận giao dịch này từ feed.")
        if item.batch_id is None:
            return {"payment_id": str(payment_id), "settlement_state": "PENDING", "batch_id": None}
        batch = repository.get_batch(item.batch_id)
        state = "SETTLED_LOCAL" if batch.state == "SETTLED_LOCAL" else "BATCHED"
        return {"payment_id": str(payment_id), "settlement_state": state, "batch_id": str(batch.id)}
