import uvicorn
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from common.app_exceptions import AppException
from core.idempotency import idempotency_error
from core.settings import get_settings
from database.idempotency import IdempotencyError
from modules.health.routes import router as health_router
from modules.membership.routes.lookup import router as lookup_router
from modules.membership.routes.member_access import router as member_router
from modules.membership.routes.membership import router as membership_router

app = FastAPI(title="napas-participants")
app.include_router(health_router)
app.include_router(membership_router)
app.include_router(member_router)
app.include_router(lookup_router)
app.add_exception_handler(IdempotencyError, idempotency_error)


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    if not request.url.path.startswith(("/v1/member", "/internal/")):
        return await request_validation_exception_handler(request, error)
    return JSONResponse(status_code=422, content={"detail": {"code": "VALIDATION_FAILED", "message": "Dữ liệu không hợp lệ."}})


@app.middleware("http")
async def member_no_store(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/v1/member", "/internal/")):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(AppException)
async def handle_app_exception(request: Request, error: AppException) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": {"code": error.code, "message": error.message}})


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)
