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
from ..services.handoffs import owned
from ..services.local_auth import authenticate, failure

router = APIRouter(prefix="/v1/gateway", tags=["signed-status"])


class Lookup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    receipt_id: UUID


def lookup(payload: bytes, headers: IngressHeaders, received_at: datetime) -> dict:
    settings = get_settings()
    if not settings.local_signed_ingress:
        raise failure(503, "SIGNED_STATUS_DISABLED", "Tra cứu ký local chưa bật.")
    authenticate(payload, headers, received_at, "/v1/gateway/status")
    try:
        data = Lookup.model_validate_json(payload)
    except ValidationError as error:
        raise failure(422, "INVALID_STATUS_REQUEST", "Tra cứu cần receipt UUID hợp lệ.") from error
    result = owned(data.receipt_id, headers.x_participant_id)
    if settings.internal_key is None:
        raise failure(503, "STATUS_UPSTREAM_UNAVAILABLE", "Chưa cấu hình tra cứu trạng thái switching.")
    try:
        with httpx.Client(verify=tls_context(), timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.get(
                settings.switching_url.rstrip("/") + f"/internal/payments/receipts/{data.receipt_id}",
                headers={"X-Internal-Key": settings.internal_key.get_secret_value()},
            )
        if response.status_code == 404:
            return result
        response.raise_for_status()
        payment = response.json()
        if (
            payment["receipt_id"] != str(data.receipt_id)
            or payment["source_bank"] != headers.x_participant_id
            or payment["processing_state"] not in {"PROCESSING", "UNKNOWN", "ACCEPTED", "REJECTED"}
        ):
            raise ValueError
        result.update({"processing_state": payment["processing_state"], "payment_id": payment["id"]})
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise failure(503, "STATUS_UPSTREAM_UNAVAILABLE", "Chưa truy vấn được trạng thái switching.") from error
    # Trạng thái bù trừ thuộc service settlement; lỗi settlement không chặn ngân hàng chốt kết quả xử lý.
    result["settlement_state"] = settlement_state(result["payment_id"]) if result["processing_state"] == "ACCEPTED" else "NOT_ELIGIBLE"
    return result


def settlement_state(payment_id: str) -> str:
    settings = get_settings()
    if settings.settlement_key is None:
        return "UNAVAILABLE"
    try:
        with httpx.Client(verify=tls_context(), timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.get(
                settings.settlement_url.rstrip("/") + f"/internal/payments/{UUID(payment_id)}/clearing",
                headers={"X-Gateway-Key": settings.settlement_key.get_secret_value()},
            )
        if response.status_code == 404:
            return "PENDING"
        response.raise_for_status()
        data = response.json()
        if data["payment_id"] != payment_id or data["settlement_state"] not in {"PENDING", "BATCHED", "SETTLED_LOCAL"}:
            raise ValueError
        return data["settlement_state"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return "UNAVAILABLE"


@router.post("/status")
async def status(request: Request, response: Response, headers: Annotated[IngressHeaders, Header()]) -> dict:
    response.headers["Cache-Control"] = "no-store"
    received_at = utc_now()
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            raise failure(413, "MESSAGE_TOO_LARGE", "Tra cứu vượt giới hạn 4096 byte.")
        body.extend(chunk)
    return await run_in_threadpool(lookup, bytes(body), headers, received_at)
