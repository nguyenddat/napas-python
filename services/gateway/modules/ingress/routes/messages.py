from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from core.security import require_internal
from core.settings import get_settings
from database.idempotency import REPLAYED_HEADER, IdempotencyError, parse_key
from services.gateway.common.app_exceptions import AppException
from services.gateway.common.type_formatters import utc_now

from ..exceptions import ParticipantUnacceptableError
from ..schemas.messages import IngressHeaders, IngressReceiptResult
from ..services.messages import accept_message
from ..services.receipts import get_receipt
from ..services.validation import participant_code

router = APIRouter(prefix="/v1/gateway", tags=["ingress"])


@router.get("/receipts/{identifier}", dependencies=[Depends(require_internal)])
def read_receipt(identifier: UUID, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    try:
        return get_receipt(identifier)
    except AppException as error:
        raise HTTPException(error.status_code, detail={"code": error.code, "message": error.message}) from error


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
async def receive_message(request: Request, response: Response, headers: Annotated[IngressHeaders, Header()]) -> IngressReceiptResult:
    # 0. Ghi nhận thời điểm gateway bắt đầu xử lý request đã qua kiểm tra header.
    received_at = utc_now()

    # 1. Kiểm tra định dạng: header qua IngressHeaders, đúng một danh tính ngân hàng gửi, content type và giới hạn body.
    if len(request.headers.getlist("x-participant-id")) != 1:
        error = ParticipantUnacceptableError()
        raise HTTPException(status_code=error.status_code, detail={"code": error.code, "message": error.message})
    try:
        headers.idempotency_key = parse_key(headers.idempotency_key)
    except IdempotencyError as error:
        raise HTTPException(status_code=error.status_code, detail={"code": error.code, "message": error.message}) from error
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

        # 2. Validation, xác thực, kiểm tra thành viên và ghi hồ sơ do service điều phối; chỉ trả kết quả sau commit.
        result, replayed = await run_in_threadpool(accept_message, payload, headers, received_at)
    except (AppException, IdempotencyError) as error:
        raise HTTPException(status_code=error.status_code, detail={"code": error.code, "message": error.message}) from error
    # 3. Lần thử lại cùng Idempotency-Key nhận lại đúng kết quả đã commit, có header đánh dấu phát lại.
    if replayed:
        response.headers[REPLAYED_HEADER] = "true"
    return result
