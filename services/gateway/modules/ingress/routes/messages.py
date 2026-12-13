from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from core.settings import get_settings
from services.gateway.common.app_exceptions import AppException
from services.gateway.common.type_formatters import utc_now

from ..exceptions import ParticipantUnacceptableError
from ..schemas.messages import IngressHeaders, IngressReceiptResult
from ..services.participants import require_active_participants
from ..services.receipts import create_receipt
from ..services.validation import participant_code, validate_message

router = APIRouter(prefix="/v1/gateway", tags=["ingress"])


@router.post(
    "/message",
    response_model=IngressReceiptResult,
    status_code=201,
    responses={
        413: {"description": "Body vượt giới hạn"},
        415: {"description": "Content-Type không hỗ trợ"},
        503: {"description": "Không lưu được hồ sơ"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/xml": {"schema": {"type": "string"}}, "text/xml": {"schema": {"type": "string"}}},
        },
    },
)
async def receive_message(request: Request, headers: Annotated[IngressHeaders, Header()]) -> IngressReceiptResult:
    # 0. Ghi nhận thời điểm gateway bắt đầu xử lý request đã qua kiểm tra header.
    received_at = utc_now()

    # 1. Kiểm tra định dạng: header qua IngressHeaders, body qua XML/XSD.
    if len(request.headers.getlist("x-participant-id")) != 1:
        error = ParticipantUnacceptableError()
        raise HTTPException(status_code=error.status_code, detail={"code": error.code, "message": error.message})
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type not in {"application/xml", "text/xml"}:
        raise HTTPException(status_code=415, detail={"code": "UNSUPPORTED_MEDIA_TYPE", "message": "Body phải là XML."})

    limit = get_settings().ingress_max_body_bytes
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(status_code=413, detail={"code": "MESSAGE_TOO_LARGE", "message": "Body vượt giới hạn cho phép."})
        body.extend(chunk)

    payload = bytes(body)
    try:
        headers.x_participant_id = participant_code(headers.x_participant_id)
        message_id, codes = await run_in_threadpool(validate_message, payload, headers.x_participant_id)

        # 2. Chỉ tiếp tục khi mọi mã ngân hàng tự khai đều ACTIVE.
        await require_active_participants(codes)

        # 3. Ghi hồ sơ tiếp nhận và chỉ trả kết quả sau khi service commit thành công.
        return await run_in_threadpool(create_receipt, payload, headers, received_at, message_id)
    except AppException as error:
        raise HTTPException(status_code=error.status_code, detail={"code": error.code, "message": error.message}) from error
