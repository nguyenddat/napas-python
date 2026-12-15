from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from common.type_formatters import format_datetime, utc_now
from core.settings import get_settings
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError

router = APIRouter(tags=["health"])


# Probe chạy trên event loop (async), không chờ luồng xử lý handler đồng bộ đang bận DB/HTTP khi tải cao.
@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "healthy", "service": "napas-participants", "timestamp": format_datetime(utc_now())}


@router.get("/ready")
def ready() -> JSONResponse:
    if get_settings().admin_key is None:
        return JSONResponse(status_code=503, content={"ready": False, "service": "napas-participants"})
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT id FROM participants WHERE 1 = 0"))
    except (SQLAlchemyError, DatabaseNotConfiguredError):
        return JSONResponse(status_code=503, content={"ready": False, "service": "napas-participants"})
    return JSONResponse(content={"ready": True, "service": "napas-participants"})
