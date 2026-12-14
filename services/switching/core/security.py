from secrets import compare_digest
from typing import Annotated

from fastapi import Header, HTTPException, Request

from .settings import get_settings

OPERATOR_COOKIE = "napas_operator_session"


def require_origin(request: Request) -> None:
    if request.headers.get("origin") != get_settings().operator_origin or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, detail={"code": "ORIGIN_REJECTED", "message": "Nguồn yêu cầu không hợp lệ."})


def require_gateway(x_internal_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or settings.gateway_key is None:
        raise HTTPException(503, detail={"code": "LOCAL_DEMO_DISABLED", "message": "Chưa cấu hình kết nối gateway local."})
    if not x_internal_key or not compare_digest(x_internal_key.encode(), settings.gateway_key.get_secret_value().encode()):
        raise HTTPException(401, detail={"code": "INTERNAL_AUTHENTICATION_FAILED", "message": "Khóa nội bộ không hợp lệ."})


def require_settlement(x_settlement_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    # Feed bù trừ chỉ dành cho service settlement, khóa riêng; không nhận khóa gateway hoặc admin.
    settings = get_settings()
    if not settings.local_demo_enabled or settings.settlement_key is None:
        raise HTTPException(503, detail={"code": "CLEARING_FEED_DISABLED", "message": "Chưa cấu hình feed bù trừ."})
    if not x_settlement_key or not compare_digest(x_settlement_key.encode(), settings.settlement_key.get_secret_value().encode()):
        raise HTTPException(401, detail={"code": "INTERNAL_AUTHENTICATION_FAILED", "message": "Khóa nội bộ không hợp lệ."})


def require_admin(request: Request, x_admin_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    settings = get_settings()
    if not settings.local_demo_enabled:
        raise HTTPException(503, detail={"code": "LOCAL_DEMO_DISABLED", "message": "Chưa bật hoặc cấu hình demo switching."})
    if x_admin_key is not None:
        if settings.admin_key is None or not compare_digest(x_admin_key.encode(), settings.admin_key.get_secret_value().encode()):
            raise HTTPException(401, detail={"code": "ADMIN_AUTHENTICATION_FAILED", "message": "Khóa quản trị không hợp lệ."})
        return
    if not request.cookies.get(OPERATOR_COOKIE):
        raise HTTPException(401, detail={"code": "ADMIN_AUTHENTICATION_FAILED", "message": "Khóa quản trị không hợp lệ."})
    from modules.operator.services.access import profile

    profile(request.cookies[OPERATOR_COOKIE])
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_origin(request)
