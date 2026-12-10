from fastapi import APIRouter

from core.settings import get_settings
from services.gateway.common.type_formatters import format_datetime, utc_now

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": get_settings().app_name,
        "timestamp": format_datetime(utc_now()),
    }


@router.get("/ready")
async def ready() -> dict[str, bool | str]:
    # shortcut: readiness chỉ kiểm tra tiến trình; bổ sung DB probe trước khi dùng để điều phối request nghiệp vụ.
    return {"ready": True, "timestamp": format_datetime(utc_now())}
