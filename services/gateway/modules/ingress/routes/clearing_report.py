from datetime import datetime
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel, ConfigDict, ValidationError
from starlette.concurrency import run_in_threadpool

from core.settings import get_settings
from services.gateway.common.http_client import tls_context
from services.gateway.common.type_formatters import utc_now

from ..schemas.messages import IngressHeaders
from ..services.local_auth import authenticate, failure

PATH = "/v1/gateway/clearing-report"
router = APIRouter(prefix="/v1/gateway", tags=["signed-clearing-report"])


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    batch_id: UUID | None = None


def report(payload: bytes, headers: IngressHeaders, received_at: datetime) -> dict:
    settings = get_settings()
    if not settings.local_signed_ingress:
        raise failure(503, "SIGNED_REPORT_DISABLED", "Báo cáo ký local chưa bật.")
    # 1. Xác thực chữ ký thành viên ACTIVE trên đúng path báo cáo; danh tính lấy từ chữ ký, không lấy từ body.
    authenticate(payload, headers, received_at, PATH)
    try:
        data = ReportRequest.model_validate_json(payload)
    except ValidationError as error:
        raise failure(422, "INVALID_REPORT_REQUEST", "Báo cáo chỉ nhận batch_id UUID tùy chọn.") from error
    if settings.settlement_key is None:
        raise failure(503, "CLEARING_REPORT_UNAVAILABLE", "Chưa cấu hình kết nối settlement.")
    bank = headers.x_participant_id

    # 2. Settlement chỉ trả nghĩa vụ và giao dịch của chính ngân hàng đã ký; kỳ không liên quan trả 404.
    path = f"/internal/members/{bank}/clearing-batches" + (f"/{data.batch_id}" if data.batch_id else "")
    try:
        with httpx.Client(verify=tls_context(), timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.get(settings.settlement_url.rstrip("/") + path, headers={"X-Gateway-Key": settings.settlement_key.get_secret_value()})
        if response.status_code == 404 and data.batch_id:
            raise failure(404, "CLEARING_BATCH_NOT_FOUND", "Không tìm thấy kỳ bù trừ của thành viên.")
        response.raise_for_status()
        body = response.json()
        if data.batch_id:
            if body["id"] != str(data.batch_id) or not isinstance(body["transactions"], list) or not isinstance(body["obligation"], dict):
                raise ValueError
            return {"participant_id": bank, "batch": body, "mode": "LOCAL_DEMO"}
        if not isinstance(body, list) or any(not isinstance(item.get("obligation"), dict) for item in body):
            raise ValueError
        return {"participant_id": bank, "batches": body, "mode": "LOCAL_DEMO"}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise failure(503, "CLEARING_REPORT_UNAVAILABLE", "Chưa truy vấn được báo cáo bù trừ.") from error


@router.post("/clearing-report")
async def clearing_report(request: Request, response: Response, headers: Annotated[IngressHeaders, Header()]) -> dict:
    response.headers["Cache-Control"] = "no-store"
    received_at = utc_now()
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            raise failure(413, "MESSAGE_TOO_LARGE", "Yêu cầu báo cáo vượt giới hạn 4096 byte.")
        body.extend(chunk)
    return await run_in_threadpool(report, bytes(body), headers, received_at)
