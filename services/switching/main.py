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
from modules.operator.routes.access import router as operator_router
from modules.payments.routes.payments import feed_router, internal_router, router
from modules.payments.services.clients import request as upstream_request
from services.switching.common.base_model import Base

app = FastAPI(title="napas-switching (LOCAL_DEMO)", debug=False)
app.include_router(router)
app.include_router(operator_router)
app.include_router(internal_router)
app.include_router(feed_router)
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
    return JSONResponse(status_code=503, content={"detail": {"code": "STORAGE_UNAVAILABLE", "message": "Kho switching chưa sẵn sàng."}})


app.add_exception_handler(SQLAlchemyError, storage_error)
app.add_exception_handler(DatabaseNotConfiguredError, storage_error)


# Probe chạy trên event loop (async), không chờ luồng xử lý handler đồng bộ đang bận DB/HTTP khi tải cao.
@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "mode": "LOCAL_DEMO"}


def check_local() -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or not (settings.admin_key or (settings.operator_username and settings.operator_password_hash)):
        raise HTTPException(503, detail={"code": "LOCAL_DEMO_DISABLED", "message": "Chưa bật hoặc cấu hình quyền demo."})
    with get_engine().connect() as connection:
        for table in Base.metadata.sorted_tables:
            connection.execute(select(table.c.id).limit(0))


@app.get("/ready")
def ready() -> dict:
    # Readiness cho load balancer/Kubernetes: chỉ cấu hình và database của switching, không phụ thuộc gateway/participants
    # để một service phía sau chậm không kéo mọi bản switching ra khỏi LB.
    check_local()
    return {"status": "ready", "mode": "LOCAL_DEMO"}


@app.get("/ready/dependencies")
def ready_dependencies() -> dict:
    settings = get_settings()
    check_local()
    try:
        for url, header, key, expected in [
            (
                settings.gateway_url.rstrip("/") + "/v1/gateway/receipts/00000000-0000-0000-0000-000000000000",
                "X-Internal-Key",
                settings.gateway_key,
                404,
            ),
            (
                settings.participants_url.rstrip("/") + "/internal/v1/participants/READINESS-PROBE",
                "X-Switching-Key",
                settings.participants_lookup_key,
                200,
            ),
        ]:
            if upstream_request("GET", url, header, key).status_code != expected:
                raise ValueError
    except (httpx.HTTPError, ValueError, HTTPException) as error:
        raise HTTPException(503, detail={"code": "DEPENDENCIES_UNAVAILABLE", "message": "Một kết nối backend chưa sẵn sàng."}) from error
    return {"status": "ready", "mode": "LOCAL_DEMO"}


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)
