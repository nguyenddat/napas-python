from base64 import b64encode
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database.idempotency import IdempotentRequest, lookup, remember
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from database.transactions import begin_write
from services.gateway.modules.ingress.models.local_auth import LocalAuthorization
from services.gateway.modules.ingress.models.receipt import IngressReceipt

from ..exceptions import ReceiptNotFoundException, ReceiptStorageError
from ..repositories.receipts import IngressReceiptRepository
from ..schemas.messages import IngressHeaders, IngressReceiptResult
from .local_auth import failure


def create_receipt(
    payload: bytes,
    headers: IngressHeaders,
    received_at: datetime,
    message_id: str,
    fingerprint: str | None,
    uetr: UUID | None,
    idempotency: IdempotentRequest,
) -> tuple[IngressReceiptResult, bool]:
    # 5.1. Xác thực đã xong trước transaction. Thứ tự khóa cố định: Idempotency-Key → sender+nonce → sender+MsgId → UETR,
    # nên không có vòng chờ (deadlock); unique constraint là lớp chặn cuối. Message khác khóa ghi song song.
    try:
        with Session(get_engine()) as session, session.begin():
            repository = IngressReceiptRepository(session)
            # 5.2. Lớp HTTP: cùng Idempotency-Key và cùng bytes thì phát lại kết quả đã commit; khác bytes trả 422.
            stored = lookup(session, idempotency)
            if fingerprint:
                # 5.3. Nonce chỉ chống replay: mọi nonce đã dùng đều bị từ chối, kể cả request ký lại giống hệt.
                begin_write(session, f"gateway:ingress:{headers.x_participant_id}:nonce:{headers.x_nonce}")
                if repository.local_nonce(headers.x_participant_id, headers.x_nonce):
                    raise failure(409, "INGRESS_NONCE_REPLAYED", "Nonce đã dùng; ký lại với nonce mới và giữ Idempotency-Key.")
                if stored:
                    # Lần thử lại hợp lệ ghi nhận nonce mới vào receipt cũ để chính request này cũng không replay được.
                    receipt = repository.get_by_id(UUID(stored.body["receipt_id"]))
                    repository.bind_nonce(receipt, headers.x_nonce, headers.x_timestamp)
                    return IngressReceiptResult.model_validate(stored.body), True
                # 5.4. Lớp nghiệp vụ: ngân hàng gửi + MsgId và UETR là duy nhất; khóa mới cho lệnh đã có là trùng lệnh, không phát lại.
                begin_write(session, f"gateway:ingress:{headers.x_participant_id}:message:{message_id}")
                existing = repository.local_message(headers.x_participant_id, message_id)
                if existing:
                    raise duplicate("INGRESS_DUPLICATE_MESSAGE", "MsgId đã được tiếp nhận với Idempotency-Key khác.", existing.receipt_id)
                if uetr is not None:
                    begin_write(session, f"gateway:ingress:uetr:{uetr}")
                    existing = repository.by_uetr(uetr)
                    if existing:
                        raise duplicate("INGRESS_DUPLICATE_UETR", "UETR đã được dùng cho lệnh khác.", None)
            elif stored:
                return IngressReceiptResult.model_validate(stored.body), True
            receipt = repository.add(
                IngressReceipt(
                    message_id=message_id,
                    claimed_participant_id=headers.x_participant_id,
                    nonce=headers.x_nonce,
                    sent_at_ms=headers.x_timestamp,
                    received_at=received_at,
                    provided_signature=headers.x_signature,
                    payload=payload,
                    payload_sha256=sha256(payload).hexdigest(),
                    created_by="gateway.ingress",
                    updated_by="gateway.ingress",
                )
            )
            if fingerprint:
                repository.authorize(receipt, fingerprint, uetr)
                repository.bind_nonce(receipt, headers.x_nonce, headers.x_timestamp)
            result = IngressReceiptResult(receipt_id=receipt.id, message_id=receipt.message_id)
            # 5.5. Lưu kết quả idempotency cùng commit với hồ sơ, nonce và handoff.
            remember(session, idempotency, 201, result.model_dump(mode="json"))
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise ReceiptStorageError from error

    return result, False


def duplicate(code: str, message: str, receipt_id: UUID | None) -> HTTPException:
    # Chỉ trả receipt_id cho chính ngân hàng gửi đã xác thực (trùng MsgId); trùng UETR không lộ receipt của bên khác.
    detail = {"code": code, "message": message}
    if receipt_id is not None:
        detail["receipt_id"] = str(receipt_id)
    return HTTPException(409, detail=detail)


def security_profile(authorization: LocalAuthorization | None, receipt_id: UUID) -> str | None:
    # Lệnh ký trước envelope V2 (chưa có UETR/Idempotency-Key) vẫn là lệnh đã xác thực theo V1; không gắn nhãn V2 cho dữ liệu cũ.
    if authorization is None or authorization.receipt_id != receipt_id:
        return None
    return "LOCAL_ED25519_V2" if authorization.uetr else "LOCAL_ED25519_V1"


def get_receipt(identifier: UUID) -> dict:
    try:
        with Session(get_engine()) as session:
            repository = IngressReceiptRepository(session)
            receipt = repository.get_by_id(identifier)
            if receipt is None:
                raise ReceiptNotFoundException
            authorization = repository.local_message(receipt.claimed_participant_id, receipt.message_id)
            return {
                "receipt_id": str(receipt.id),
                "message_id": receipt.message_id,
                "claimed_participant_id": receipt.claimed_participant_id,
                "verification_status": receipt.verification_status,
                "payload_sha256": receipt.payload_sha256,
                "payload_base64": b64encode(receipt.payload).decode("ascii"),
                "local_security_profile": security_profile(authorization, receipt.id),
            }
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise ReceiptStorageError from error
