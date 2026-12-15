from secrets import compare_digest
from typing import Annotated

import httpx
from fastapi import Depends, Header, HTTPException, Request

from services.settlement.common.http_client import tls_context

from .settings import get_settings

OPERATOR_COOKIE = "napas_operator_session"


def require_origin(request: Request) -> None:
    if request.headers.get("origin") != get_settings().operator_origin or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, detail={"code": "ORIGIN_REJECTED", "message": "Nguồn yêu cầu không hợp lệ."})


def operator_session(token: str) -> str:
    # Phiên operator do switching cấp; settlement chỉ xác minh qua HTTP, không đọc bảng phiên của service khác.
    settings = get_settings()
    try:
        with httpx.Client(verify=tls_context(), timeout=settings.timeout, follow_redirects=False, trust_env=False) as client:
            response = client.get(settings.switching_url.rstrip("/") + "/v1/operator/me", cookies={OPERATOR_COOKIE: token})
        if response.status_code == 401:
            raise HTTPException(401, detail={"code": "ADMIN_AUTHENTICATION_FAILED", "message": "Phiên vận hành không hợp lệ."})
        response.raise_for_status()
        profile = response.json()
        username = profile.get("username")
        if profile.get("role") != "LOCAL_OPERATOR" or not isinstance(username, str) or not 0 < len(username) <= 55:
            raise ValueError
    except (httpx.HTTPError, ValueError, TypeError, AttributeError) as error:
        raise HTTPException(503, detail={"code": "OPERATOR_SESSION_UNAVAILABLE", "message": "Chưa xác minh được phiên vận hành."}) from error
    return "operator:" + username


def require_operator(request: Request, x_admin_key: Annotated[str | None, Header(max_length=512)] = None) -> str:
    # Trả định danh người thao tác cho cột audit: tài khoản operator do switching xác minh hoặc khóa quản trị.
    settings = get_settings()
    if not settings.local_demo_enabled:
        raise HTTPException(503, detail={"code": "LOCAL_DEMO_DISABLED", "message": "Chưa bật demo settlement."})
    if x_admin_key is not None:
        if settings.admin_key is None or not compare_digest(x_admin_key.encode(), settings.admin_key.get_secret_value().encode()):
            raise HTTPException(401, detail={"code": "ADMIN_AUTHENTICATION_FAILED", "message": "Khóa quản trị không hợp lệ."})
        return "admin-key"
    token = request.cookies.get(OPERATOR_COOKIE)
    if not token:
        raise HTTPException(401, detail={"code": "ADMIN_AUTHENTICATION_FAILED", "message": "Khóa quản trị không hợp lệ."})
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_origin(request)
    return operator_session(token)


type Operator = Annotated[str, Depends(require_operator)]


def require_gateway(x_gateway_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or settings.gateway_key is None:
        raise HTTPException(503, detail={"code": "GATEWAY_LINK_DISABLED", "message": "Chưa cấu hình kết nối gateway."})
    if not x_gateway_key or not compare_digest(x_gateway_key.encode(), settings.gateway_key.get_secret_value().encode()):
        raise HTTPException(401, detail={"code": "INTERNAL_AUTHENTICATION_FAILED", "message": "Khóa nội bộ không hợp lệ."})
