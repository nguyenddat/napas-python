from datetime import datetime

from core.settings import get_settings
from database.idempotency import IdempotentRequest
from database.idempotency import fingerprint as request_fingerprint

from ..schemas.messages import IngressHeaders, IngressReceiptResult
from .local_auth import authenticate, validate_profile
from .participants import require_active_participants
from .receipts import create_receipt
from .validation import validate_message

PATH = "/v1/gateway/message"


def accept_message(payload: bytes, headers: IngressHeaders, received_at: datetime) -> tuple[IngressReceiptResult, bool]:
    # 1. Kiểm tra XML/XSD và profile agent; ngân hàng gửi trong DbtrAgt phải khớp X-Participant-ID.
    message_id, codes = validate_message(payload, headers.x_participant_id)

    fingerprint = uetr = None
    if get_settings().local_signed_ingress:
        # 2. Xác thực ngân hàng gửi: timestamp, ACTIVE/public key hiện hành qua tra cứu quyền hẹp và chữ ký Ed25519.
        fingerprint = authenticate(payload, headers, received_at)
        # 3. Kiểm tra profile nghiệp vụ local một lệnh VND trước khi tra cứu bên nhận.
        uetr = validate_profile(payload, headers.x_participant_id, message_id)
        # 4. Mọi ngân hàng nhận phải ACTIVE tại thời điểm tra cứu.
        require_active_participants([code for code in codes if code != headers.x_participant_id])
    else:
        # 2. Chế độ legacy UNSIGNED chỉ kiểm tra mọi mã ngân hàng tự khai đều ACTIVE; không phải xác thực.
        require_active_participants(codes)

    # 5. Ghi hồ sơ cùng bản ghi Idempotency-Key theo ngân hàng gửi; chỉ trả kết quả sau commit.
    idempotency = IdempotentRequest("gateway:message", headers.x_participant_id, headers.idempotency_key, request_fingerprint("POST", PATH, payload))
    return create_receipt(payload, headers, received_at, message_id, fingerprint, uetr, idempotency)
