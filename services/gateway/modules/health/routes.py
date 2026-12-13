import httpx
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from core.settings import get_settings
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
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
def ready() -> JSONResponse:
    settings = get_settings()
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT id FROM ingress_receipts LIMIT 0"))
            if settings.local_signed_ingress:
                connection.execute(text("SELECT id FROM ingress_local_authorizations LIMIT 0"))
                connection.execute(text("SELECT id FROM ingress_local_nonces LIMIT 0"))
                connection.execute(text("SELECT id FROM ingress_handoffs LIMIT 0"))
        if settings.local_signed_ingress:
            if settings.participants_key is None or settings.internal_key is None:
                raise ValueError
            with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as client:
                response = client.get(
                    settings.participants_url.rstrip("/") + "/v1/participants?limit=1",
                    headers={"X-Admin-Key": settings.participants_key.get_secret_value()},
                )
                response.raise_for_status()
    except (SQLAlchemyError, DatabaseNotConfiguredError, httpx.HTTPError, ValueError):
        return JSONResponse(status_code=503, content={"ready": False})
    return JSONResponse(content={"ready": True, "timestamp": format_datetime(utc_now())})
