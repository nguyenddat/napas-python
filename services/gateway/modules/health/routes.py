from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from core.settings import get_settings
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from modules.ingress.services.participants import participant_lookup
from services.gateway.common.app_exceptions import AppException
from services.gateway.common.type_formatters import format_datetime, utc_now

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": get_settings().app_name,
        "timestamp": format_datetime(utc_now()),
    }


def check_local() -> None:
    settings = get_settings()
    with get_engine().connect() as connection:
        connection.execute(text("SELECT id FROM ingress_receipts LIMIT 0"))
        if settings.local_signed_ingress:
            connection.execute(text("SELECT id FROM ingress_local_authorizations LIMIT 0"))
            connection.execute(text("SELECT id FROM ingress_local_nonces LIMIT 0"))
            connection.execute(text("SELECT id FROM ingress_handoffs LIMIT 0"))
    if settings.local_signed_ingress and settings.internal_key is None:
        raise ValueError


@router.get("/ready")
def ready() -> JSONResponse:
    # Readiness cho load balancer/Kubernetes chỉ kiểm tra cấu hình và database của chính gateway:
    # participants chậm không được kéo mọi bản gateway ra khỏi LB (lỗi dây chuyền); request cần participants tự trả 503.
    try:
        check_local()
    except (SQLAlchemyError, DatabaseNotConfiguredError, ValueError):
        return JSONResponse(status_code=503, content={"ready": False})
    return JSONResponse(content={"ready": True, "timestamp": format_datetime(utc_now())})


@router.get("/ready/dependencies")
def ready_dependencies() -> JSONResponse:
    # Kiểm tra sâu cho giám sát/khởi động có thứ tự: thêm tra cứu mã thăm dò ở participants (cấu hình, quyền hẹp, kết nối);
    # không phải xác thực ngân hàng.
    try:
        check_local()
        with participant_lookup() as lookup:
            lookup("READINESS-PROBE")
    except (SQLAlchemyError, DatabaseNotConfiguredError, AppException, ValueError):
        return JSONResponse(status_code=503, content={"ready": False})
    return JSONResponse(content={"ready": True, "timestamp": format_datetime(utc_now())})
