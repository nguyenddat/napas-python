from datetime import datetime
from typing import Annotated

import httpx
from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from core.settings import get_settings
from services.gateway.common.http_client import tls_context
from services.gateway.common.type_formatters import utc_now

from ..schemas.messages import IngressHeaders
from ..services.local_auth import authenticate, failure

PATH = "/v1/gateway/account-inquiry"
router = APIRouter(prefix="/v1/gateway", tags=["signed-account-inquiry"])
UPSTREAM_REJECTIONS = {
    404: ("BANK_NOT_CONNECTED", "Ngân hàng nhận chưa kết nối NAPAS."),
    409: ("PARTICIPANT_NOT_ACTIVE", "Ngân hàng gửi hoặc nhận chưa hoạt động."),
    422: ("INVALID_INQUIRY_REQUEST", "Yêu cầu tra cứu không hợp lệ."),
}


class InquiryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    destination_bank: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")
    account_number: str = Field(pattern=r"^[A-Za-z0-9-]{1,34}$")


def inquire(payload: bytes, headers: IngressHeaders, received_at: datetime) -> dict:
    settings = get_settings()
    if not settings.local_signed_ingress:
        raise failure(503, "SIGNED_INQUIRY_DISABLED", "Tra cứu ký local chưa bật.")
    # 1. Xác thực chữ ký thành viên ACTIVE trên đúng path tra cứu; ngân hàng gửi lấy từ chữ ký, không lấy từ body.
    authenticate(payload, headers, received_at, PATH)
    try:
        data = InquiryRequest.model_validate_json(payload)
    except ValidationError as error:
        raise failure(422, "INVALID_INQUIRY_REQUEST", "Tra cứu cần mã ngân hàng nhận và số tài khoản hợp lệ.") from error
    if settings.internal_key is None:
        raise failure(503, "ACCOUNT_INQUIRY_UNAVAILABLE", "Chưa cấu hình kết nối switching.")
    bank = headers.x_participant_id

    # 2. Switching kiểm tra tư cách hai bên và hỏi ngân hàng nhận; gateway chỉ chuyển tiếp và kiểm tra hợp đồng phản hồi.
    try:
        with httpx.Client(verify=tls_context(), timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.post(
                settings.switching_url.rstrip("/") + "/internal/payments/account-inquiries",
                headers={"X-Internal-Key": settings.internal_key.get_secret_value()},
                json={"source_bank": bank, **data.model_dump()},
            )
        if response.status_code in UPSTREAM_REJECTIONS:
            raise failure(response.status_code, *UPSTREAM_REJECTIONS[response.status_code])
        response.raise_for_status()
        result = response.json()
        if (
            result["source_bank"] != bank
            or result["destination_bank"] != data.destination_bank
            or result["account_number"] != data.account_number
            or result["status"] not in {"FOUND", "NOT_FOUND"}
            or (result["status"] == "FOUND") != isinstance(result["account_name"], str)
        ):
            raise ValueError
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise failure(503, "ACCOUNT_INQUIRY_UNAVAILABLE", "Chưa tra cứu được tài khoản người nhận.") from error
    return {
        "participant_id": bank,
        "inquiry_id": result["inquiry_id"],
        "destination_bank": data.destination_bank,
        "account_number": data.account_number,
        "status": result["status"],
        "account_name": result["account_name"],
    }


@router.post("/account-inquiry")
async def account_inquiry(request: Request, response: Response, headers: Annotated[IngressHeaders, Header()]) -> dict:
    response.headers["Cache-Control"] = "no-store"
    received_at = utc_now()
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            raise failure(413, "MESSAGE_TOO_LARGE", "Yêu cầu tra cứu vượt giới hạn 4096 byte.")
        body.extend(chunk)
    return await run_in_threadpool(inquire, bytes(body), headers, received_at)
