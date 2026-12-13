from base64 import b64encode
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import get_settings
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from services.gateway.modules.ingress.models.receipt import IngressReceipt

from ..exceptions import ReceiptNotFoundException, ReceiptStorageError
from ..repositories.receipts import IngressReceiptRepository
from ..schemas.messages import IngressHeaders, IngressReceiptResult
from .local_auth import authenticate, failure, validate_profile


def create_receipt(payload: bytes, headers: IngressHeaders, received_at: datetime, message_id: str) -> IngressReceiptResult:
    # 2. Profile ký local opt-in: xác thực trước transaction, không giữ khóa DB khi gọi participants.
    fingerprint = None
    if get_settings().local_signed_ingress:
        fingerprint = authenticate(payload, headers, received_at)
        validate_profile(payload, headers.x_participant_id, message_id)
    # 3. Ghi hồ sơ; chế độ local khóa ghi và gắn nonce/bằng chứng cùng commit.
    try:
        with Session(get_engine()) as session, session.begin():
            repository = IngressReceiptRepository(session)
            if fingerprint:
                if session.bind.dialect.name != "sqlite":
                    raise failure(503, "LOCAL_DATABASE_UNSUPPORTED", "Profile ký local chỉ hỗ trợ SQLite đã kiểm tra.")
                session.execute(text("BEGIN IMMEDIATE"))
                nonce = repository.local_nonce(headers.x_participant_id, headers.x_nonce)
                if nonce:
                    if (nonce.sent_at_ms, nonce.payload_sha256) != (headers.x_timestamp, sha256(payload).hexdigest()):
                        raise failure(409, "INGRESS_NONCE_CONFLICT", "Nonce đã dùng với envelope khác.")
                    receipt = repository.get_by_id(nonce.receipt_id)
                    return IngressReceiptResult(receipt_id=receipt.id, message_id=receipt.message_id)
                authorization = repository.local_message(headers.x_participant_id, message_id)
                if authorization:
                    receipt = repository.get_by_id(authorization.receipt_id)
                    if receipt.payload != payload:
                        raise failure(409, "INGRESS_MESSAGE_CONFLICT", "MsgId đã dùng với bytes XML khác.")
                    repository.bind_nonce(receipt, headers.x_nonce, headers.x_timestamp)
                    return IngressReceiptResult(receipt_id=receipt.id, message_id=receipt.message_id)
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
                repository.authorize(receipt, fingerprint)
                repository.bind_nonce(receipt, headers.x_nonce, headers.x_timestamp)
            result = IngressReceiptResult(receipt_id=receipt.id, message_id=receipt.message_id)
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise ReceiptStorageError from error

    return result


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
                "local_security_profile": "LOCAL_ED25519_V1" if authorization and authorization.receipt_id == receipt.id else None,
            }
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise ReceiptStorageError from error
