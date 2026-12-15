from datetime import datetime
from hashlib import sha256
from typing import Annotated

import httpx
from pydantic import Field, TypeAdapter

from core.settings import get_settings
from services.gateway.common.http_client import tls_context

from ..schemas.messages import IngressHeaders
from .local_auth import authenticate, failure

PATH = "/v1/gateway/participants"
type Code = Annotated[str, Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
type Name = Annotated[str, Field(min_length=1, max_length=255, pattern=r"\S")]
DIRECTORY = TypeAdapter(dict[Code, Name])


def directory(payload: bytes, headers: IngressHeaders, received_at: datetime) -> dict:
    # 1. Xác thực ngân hàng gọi bằng chữ ký V2 trên đúng đường dẫn chỉ đọc.
    settings = get_settings()
    if not settings.local_signed_ingress or settings.internal_key is None:
        raise failure(503, "DIRECTORY_UNAVAILABLE", "Chưa cấu hình tra cứu danh bạ có ký.")
    authenticate(payload, headers, received_at, PATH)
    if payload != b"{}" or headers.idempotency_key is not None:
        raise failure(422, "INVALID_DIRECTORY_REQUEST", "Tra cứu danh bạ cần nội dung {} và không dùng Idempotency-Key.")

    # 2. Chỉ nhận mã và tên của các ngân hàng đang hoạt động có tuyến tại switching.
    try:
        with httpx.Client(verify=tls_context(), timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.get(
                settings.switching_url.rstrip("/") + "/internal/payments/participants",
                headers={"X-Internal-Key": settings.internal_key.get_secret_value()},
            )
        response.raise_for_status()
        receivers = DIRECTORY.validate_json(response.content)
    except (httpx.HTTPError, ValueError) as error:
        raise failure(503, "DIRECTORY_UNAVAILABLE", "Chưa đọc được danh bạ ngân hàng.") from error

    # 3. Loại chính bên gửi và định danh phiên bản theo nội dung danh bạ.
    receivers.pop(headers.x_participant_id, None)
    version = sha256(DIRECTORY.dump_json(receivers)).hexdigest()
    return {
        "participant_id": headers.x_participant_id,
        "version": version,
        "participants": [{"code": code, "name": name, "status": "ACTIVE"} for code, name in receivers.items()],
    }
