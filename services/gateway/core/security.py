from secrets import compare_digest
from typing import Annotated

from fastapi import Header, HTTPException

from core.settings import get_settings


def require_internal(x_internal_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    key = get_settings().internal_key
    if key is None:
        raise HTTPException(503, detail={"code": "INTERNAL_ACCESS_NOT_CONFIGURED", "message": "Chưa cấu hình truy cập nội bộ."})
    if x_internal_key is None or not compare_digest(x_internal_key.encode(), key.get_secret_value().encode()):
        raise HTTPException(401, detail={"code": "INTERNAL_AUTHENTICATION_FAILED", "message": "Khóa nội bộ không hợp lệ."})
