import uvicorn
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from core.idempotency import idempotency_error
from core.settings import get_settings
from database.idempotency import IdempotencyError
from modules.health.routes import router as health_router
from modules.ingress.exceptions import ParticipantUnacceptableError
from modules.ingress.routes.account_inquiry import router as account_inquiry_router
from modules.ingress.routes.clearing_report import router as clearing_report_router
from modules.ingress.routes.directory import router as directory_router
from modules.ingress.routes.handoffs import router as handoff_router
from modules.ingress.routes.messages import router as ingress_router
from modules.ingress.routes.status import router as status_router
from services.gateway.common.app_exceptions import AppException

settings = get_settings()
app = FastAPI(title=settings.app_name, debug=settings.debug)
app.include_router(health_router)
app.include_router(ingress_router)
app.include_router(handoff_router)
app.include_router(status_router)
app.include_router(clearing_report_router)
app.include_router(account_inquiry_router)
app.include_router(directory_router)
app.add_exception_handler(IdempotencyError, idempotency_error)


@app.exception_handler(RequestValidationError)
async def safe_participant_validation(request: Request, error: RequestValidationError) -> JSONResponse:
    # Danh tính ngân hàng tự khai sai định dạng trả cùng lỗi với thành viên không được chấp nhận, không phản chiếu giá trị.
    if request.url.path == "/v1/gateway/message" and any(item["loc"][-1] in {"x-participant-id", "x_participant_id"} for item in error.errors()):
        failure = ParticipantUnacceptableError()
        return JSONResponse(status_code=failure.status_code, content={"detail": {"code": failure.code, "message": failure.message}})
    return await request_validation_exception_handler(request, error)


@app.exception_handler(AppException)
async def application_error(request: Request, error: AppException) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": {"code": error.code, "message": error.message}})


if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port, log_level=settings.log_level.lower())
