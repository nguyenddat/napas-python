from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi.encoders import jsonable_encoder
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database.idempotency import IdempotentRequest, lookup, remember
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from database.transactions import begin_read
from services.gateway.common.type_formatters import utc_now
from services.gateway.modules.ingress.models.local_auth import ReceiptHandoff
from services.gateway.modules.ingress.models.receipt import IngressReceipt

from ..exceptions import ReceiptStorageError
from ..repositories.handoffs import HandoffRepository
from ..schemas.handoffs import HandoffResult
from .local_auth import failure


@contextmanager
def transaction(*, write: bool = False) -> Iterator[Session]:
    try:
        with Session(get_engine()) as session, session.begin():
            # Ghi outbox dùng khóa dòng (FOR UPDATE / SKIP LOCKED), không khóa toàn service: nhiều worker claim song song.
            if not write:
                begin_read(session)
            yield session
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise ReceiptStorageError from error


def result(handoff: ReceiptHandoff) -> dict:
    return {
        name: getattr(handoff, name)
        for name in [
            "receipt_id",
            "state",
            "attempts",
            "available_at",
            "lease_token",
            "lease_expires_at",
            "last_error",
            "payment_id",
            "processing_state",
        ]
    }


def saved(session: Session, idempotency: IdempotentRequest, handoff: ReceiptHandoff) -> tuple[dict, bool]:
    # Lưu kết quả cùng commit với thay đổi outbox để lần gửi lại cùng Idempotency-Key nhận đúng kết quả này.
    body = jsonable_encoder(result(handoff))
    remember(session, idempotency, 200, body)
    return body, False


def get(receipt_id: UUID) -> dict:
    with transaction() as session:
        handoff = HandoffRepository(session).get(receipt_id)
        if handoff is None:
            raise failure(404, "HANDOFF_NOT_FOUND", "Không có outbox cho receipt này.")
        return result(handoff)


def owned(receipt_id: UUID, participant: str) -> dict:
    with transaction() as session:
        receipt = session.get(IngressReceipt, receipt_id)
        handoff = HandoffRepository(session).get(receipt_id)
        if receipt is None or receipt.claimed_participant_id != participant or handoff is None:
            raise failure(404, "RECEIPT_NOT_FOUND", "Không tìm thấy receipt ký local của thành viên.")
        return {
            "receipt_id": receipt_id,
            "delivery_state": handoff.state,
            "payment_id": handoff.payment_id,
            "processing_state": handoff.processing_state,
            "settlement_state": "NOT_ELIGIBLE",
            "mode": "LOCAL_DEMO",
        }


def claim(idempotency: IdempotentRequest) -> tuple[dict | None, bool]:
    # 1. Khóa dòng việc đến hạn (bỏ qua dòng worker khác đang giữ) và cấp lease 120 giây; crash để lại lease có thể thu hồi.
    # Worker mất phản hồi claim gửi lại cùng Idempotency-Key để nhận đúng lease đã cấp, không giữ thêm việc khác.
    with transaction(write=True) as session:
        stored = lookup(session, idempotency)
        if stored:
            return stored.body, True
        handoff = HandoffRepository(session).available(utc_now())
        if handoff is None:
            return None, False
        if handoff.attempts >= 8:
            handoff.state = "FAILED"
            handoff.last_error = "LEASE_EXPIRED_RETRIES_EXHAUSTED"
            return None, False
        handoff.state = "LEASED"
        handoff.attempts += 1
        handoff.lease_token = str(uuid4())
        handoff.lease_expires_at = utc_now() + timedelta(seconds=120)
        handoff.updated_by = "switching.worker"
        return saved(session, idempotency, handoff)


def finish(receipt_id: UUID, data: HandoffResult, idempotency: IdempotentRequest) -> tuple[dict, bool]:
    # 2. Chỉ worker còn giữ lease được ghi kết quả; ack lặp cùng khóa phát lại kết quả, ack lặp khóa khác cùng bằng chứng không đổi trạng thái.
    with transaction(write=True) as session:
        stored = lookup(session, idempotency)
        if stored:
            return stored.body, True
        handoff = HandoffRepository(session).get(receipt_id, lock=True)
        if handoff is None:
            raise failure(404, "HANDOFF_NOT_FOUND", "Không có outbox cho receipt này.")
        same_token = handoff.lease_token == str(data.lease_token)
        if handoff.state == "DELIVERED" and same_token and data.delivery_state == "DELIVERED":
            if (handoff.payment_id, handoff.processing_state) == (data.payment_id, data.processing_state):
                return saved(session, idempotency, handoff)
        if handoff.state != "LEASED" or not same_token or handoff.lease_expires_at <= utc_now():
            raise failure(409, "HANDOFF_LEASE_LOST", "Lease không còn hiệu lực; không ghi đè kết quả worker khác.")
        if data.payment_id is not None:
            if handoff.payment_id is not None and handoff.payment_id != data.payment_id:
                raise failure(409, "HANDOFF_PAYMENT_CONFLICT", "Không thay định danh payment đã ghi nhận.")
            handoff.payment_id = data.payment_id
        if data.processing_state is not None:
            handoff.processing_state = data.processing_state
        handoff.last_error = data.reason if data.delivery_state != "DELIVERED" else None
        if data.delivery_state == "DELIVERED":
            handoff.state = "DELIVERED"
        elif data.delivery_state == "FAILED" or handoff.attempts >= 8:
            handoff.state = "FAILED"
        else:
            handoff.state = "PENDING"
            handoff.available_at = utc_now() + timedelta(seconds=min(2**handoff.attempts, 300))
        return saved(session, idempotency, handoff)


def retry(receipt_id: UUID, idempotency: IdempotentRequest) -> tuple[dict, bool]:
    # 3. Lệnh thất bại được giữ để vận hành đối soát; requeue không tạo payment hay receipt mới, cùng khóa thì phát lại.
    with transaction(write=True) as session:
        stored = lookup(session, idempotency)
        if stored:
            return stored.body, True
        handoff = HandoffRepository(session).get(receipt_id, lock=True)
        if handoff is None:
            raise failure(404, "HANDOFF_NOT_FOUND", "Không có outbox cho receipt này.")
        if handoff.state != "FAILED":
            raise failure(409, "HANDOFF_NOT_FAILED", "Chỉ requeue outbox FAILED sau khi đối soát.")
        handoff.state, handoff.attempts = "PENDING", 0
        handoff.available_at = utc_now()
        handoff.lease_token = None
        return saved(session, idempotency, handoff)
