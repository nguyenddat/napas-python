from secrets import compare_digest
from typing import Annotated

from fastapi import Header, HTTPException

from core.settings import get_settings


def require_admin(x_admin_key: Annotated[str | None, Header(max_length=512)] = None) -> str:
    configured = get_settings().admin_key
    if configured is None:
        raise HTTPException(503, detail={"code": "ADMIN_ACCESS_NOT_CONFIGURED", "message": "Chưa cấu hình quyền quản trị."})
    if x_admin_key is None or not compare_digest(x_admin_key.encode(), configured.get_secret_value().encode()):
        raise HTTPException(401, detail={"code": "ADMIN_AUTHENTICATION_FAILED", "message": "Khóa quản trị không hợp lệ."})
    # shortcut: khóa chung chỉ xác định vai trò quản trị; dùng IAM khi cần audit theo từng người.
    return "participants.admin"


def require_internal_lookup(
    x_gateway_key: Annotated[str | None, Header(max_length=512)] = None,
    x_switching_key: Annotated[str | None, Header(max_length=512)] = None,
) -> str:
    # Gateway và switching dùng header/credential riêng, chỉ đọc; gửi cả hai header bị từ chối để định danh bên gọi rõ ràng.
    settings = get_settings()
    if settings.gateway_lookup_key is None and settings.switching_lookup_key is None:
        raise HTTPException(503, detail={"code": "LOOKUP_NOT_CONFIGURED", "message": "Chưa cấu hình tra cứu nội bộ."})
    if (x_gateway_key is None) != (x_switching_key is None):
        caller, presented, configured = (
            ("gateway", x_gateway_key, settings.gateway_lookup_key)
            if x_gateway_key
            else ("switching", x_switching_key, settings.switching_lookup_key)
        )
        if configured is not None and compare_digest(presented.encode(), configured.get_secret_value().encode()):
            return caller
    raise HTTPException(401, detail={"code": "LOOKUP_AUTHENTICATION_FAILED", "message": "Không có quyền tra cứu nội bộ."})
