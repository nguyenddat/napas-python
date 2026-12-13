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


def require_gateway_lookup(x_gateway_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    configured = get_settings().gateway_lookup_key
    if configured is None:
        raise HTTPException(503, detail={"code": "LOOKUP_NOT_CONFIGURED", "message": "Chưa cấu hình tra cứu nội bộ."})
    if x_gateway_key is None or not compare_digest(x_gateway_key.encode(), configured.get_secret_value().encode()):
        raise HTTPException(401, detail={"code": "LOOKUP_AUTHENTICATION_FAILED", "message": "Không có quyền tra cứu nội bộ."})
