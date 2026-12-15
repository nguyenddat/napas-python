import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from core.idempotency import idempotency_error
from core.settings import get_settings
from database.idempotency import IdempotencyError
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from modules.clearing.routes.clearing import internal_router
from modules.clearing.routes.clearing import router as clearing_router
from modules.settlement.routes.settlement import router as settlement_router
from services.settlement.common.base_model import Base
from services.settlement.common.http_client import tls_context

app = FastAPI(title="napas-settlement (LOCAL_DEMO)", debug=False)
app.include_router(clearing_router)
app.include_router(settlement_router)
app.include_router(internal_router)
app.add_exception_handler(IdempotencyError, idempotency_error)


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": {"code": "VALIDATION_FAILED", "message": "Dữ liệu không hợp lệ."}})


async def storage_error(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": {"code": "STORAGE_UNAVAILABLE", "message": "Kho settlement chưa sẵn sàng."}})


app.add_exception_handler(SQLAlchemyError, storage_error)
app.add_exception_handler(DatabaseNotConfiguredError, storage_error)


# Probe chạy trên event loop (async), không chờ luồng xử lý handler đồng bộ đang bận DB/HTTP khi tải cao.
@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "mode": "LOCAL_DEMO"}


def upstream_status(url: str, header: str, key) -> int:
    if key is None:
        raise ValueError
    with httpx.Client(verify=tls_context(), timeout=get_settings().timeout, follow_redirects=False, trust_env=False) as client:
        return client.get(url, headers={header: key.get_secret_value()}).status_code


def check_local() -> None:
    if not get_settings().local_demo_enabled:
        raise HTTPException(503, detail={"code": "LOCAL_DEMO_DISABLED", "message": "Chưa bật demo settlement."})
    with get_engine().connect() as connection:
        for table in Base.metadata.sorted_tables:
            connection.execute(select(table.c.id).limit(0))


@app.get("/ready")
def ready() -> dict:
    # Readiness cho load balancer/Kubernetes: chỉ cấu hình và database của settlement, không phụ thuộc switching/participants.
    check_local()
    return {"status": "ready", "mode": "LOCAL_DEMO"}


@app.get("/ready/dependencies")
def ready_dependencies() -> dict:
    settings = get_settings()
    check_local()
    try:
        # Feed switching và tra cứu participants đều dùng khóa riêng của settlement.
        checks = [
            (settings.switching_url.rstrip("/") + "/internal/clearing-feed?limit=1", "X-Settlement-Key", settings.switching_feed_key),
            (
                settings.participants_url.rstrip("/") + "/internal/v1/participants/READINESS-PROBE",
                "X-Settlement-Key",
                settings.participants_lookup_key,
            ),
        ]
        for url, header, key in checks:
            if upstream_status(url, header, key) != 200:
                raise ValueError
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(503, detail={"code": "DEPENDENCIES_UNAVAILABLE", "message": "Một kết nối backend chưa sẵn sàng."}) from error
    return {"status": "ready", "mode": "LOCAL_DEMO"}


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)
