from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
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
        engine = get_engine()
        if engine.dialect.name != "sqlite":
            raise failure(503, "LOCAL_DATABASE_UNSUPPORTED", "Outbox local chỉ hỗ trợ SQLite.")
        with Session(engine) as session, session.begin():
            session.execute(text("BEGIN IMMEDIATE" if write else "BEGIN"))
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


def claim() -> dict | None:
    # 1. Khóa ghi và cấp lease 120 giây cho một receipt; crash để lại lease có thể thu hồi.
    with transaction(write=True) as session:
        handoff = HandoffRepository(session).available(utc_now())
        if handoff is None:
            return None
        if handoff.attempts >= 8:
            handoff.state = "FAILED"
            handoff.last_error = "LEASE_EXPIRED_RETRIES_EXHAUSTED"
            return None
        handoff.state = "LEASED"
        handoff.attempts += 1
        handoff.lease_token = str(uuid4())
        handoff.lease_expires_at = utc_now() + timedelta(seconds=120)
        handoff.updated_by = "switching.worker"
        return result(handoff)


def finish(receipt_id: UUID, data: HandoffResult) -> dict:
    # 2. Chỉ worker còn giữ lease được ghi kết quả; ack lặp cùng bằng chứng không đổi trạng thái.
    with transaction(write=True) as session:
        handoff = HandoffRepository(session).get(receipt_id)
        if handoff is None:
            raise failure(404, "HANDOFF_NOT_FOUND", "Không có outbox cho receipt này.")
        same_token = handoff.lease_token == str(data.lease_token)
        if handoff.state == "DELIVERED" and same_token and data.delivery_state == "DELIVERED":
            if (handoff.payment_id, handoff.processing_state) == (data.payment_id, data.processing_state):
                return result(handoff)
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
        return result(handoff)


def retry(receipt_id: UUID) -> dict:
    # 3. Lệnh thất bại được giữ để vận hành đối soát; requeue không tạo payment hay receipt mới.
    with transaction(write=True) as session:
        handoff = HandoffRepository(session).get(receipt_id)
        if handoff is None:
            raise failure(404, "HANDOFF_NOT_FOUND", "Không có outbox cho receipt này.")
        if handoff.state != "FAILED":
            raise failure(409, "HANDOFF_NOT_FAILED", "Chỉ requeue outbox FAILED sau khi đối soát.")
        handoff.state, handoff.attempts = "PENDING", 0
        handoff.available_at = utc_now()
        handoff.lease_token = None
        return result(handoff)
