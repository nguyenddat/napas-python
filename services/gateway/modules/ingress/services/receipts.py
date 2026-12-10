from datetime import datetime
from hashlib import sha256

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from services.gateway.modules.ingress.models.receipt import IngressReceipt

from ..exceptions import ReceiptStorageError
from ..repositories.receipts import IngressReceiptRepository
from ..schemas.messages import IngressHeaders, IngressReceiptResult


def create_receipt(payload: bytes, headers: IngressHeaders, received_at: datetime, message_id: str) -> IngressReceiptResult:
    # 2. Ghi hồ sơ tiếp nhận; nguồn gửi vẫn chưa được xác thực.
    try:
        with Session(get_engine()) as session, session.begin():
            receipt = IngressReceiptRepository(session).add(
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
            result = IngressReceiptResult(receipt_id=receipt.id, message_id=receipt.message_id)
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise ReceiptStorageError from error

    return result
