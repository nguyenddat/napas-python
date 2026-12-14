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
    x_settlement_key: Annotated[str | None, Header(max_length=512)] = None,
) -> str:
    # Gateway, switching và settlement dùng header/credential riêng, chỉ đọc; gửi nhiều header bị từ chối để định danh bên gọi rõ ràng.
    settings = get_settings()
    callers = [
        ("gateway", x_gateway_key, settings.gateway_lookup_key),
        ("switching", x_switching_key, settings.switching_lookup_key),
        ("settlement", x_settlement_key, settings.settlement_lookup_key),
    ]
    if all(configured is None for _, _, configured in callers):
        raise HTTPException(503, detail={"code": "LOOKUP_NOT_CONFIGURED", "message": "Chưa cấu hình tra cứu nội bộ."})
    presented = [(caller, value, configured) for caller, value, configured in callers if value is not None]
    if len(presented) == 1:
        caller, value, configured = presented[0]
        if configured is not None and compare_digest(value.encode(), configured.get_secret_value().encode()):
            return caller
    raise HTTPException(401, detail={"code": "LOOKUP_AUTHENTICATION_FAILED", "message": "Không có quyền tra cứu nội bộ."})
