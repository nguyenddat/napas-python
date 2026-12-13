import uvicorn
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from core.settings import get_settings
from modules.health.routes import router as health_router
from modules.ingress.exceptions import ParticipantUnacceptableError
from modules.ingress.routes.messages import router as ingress_router

settings = get_settings()
app = FastAPI(title=settings.app_name, debug=settings.debug)
app.include_router(health_router)
app.include_router(ingress_router)


@app.exception_handler(RequestValidationError)
async def safe_participant_validation(request: Request, error: RequestValidationError) -> JSONResponse:
    if request.url.path == "/v1/gateway/message" and any(item["loc"][-1] in {"x-participant-id", "x_participant_id"} for item in error.errors()):
        failure = ParticipantUnacceptableError()
        return JSONResponse(status_code=422, content={"detail": {"code": failure.code, "message": failure.message}})
    return await request_validation_exception_handler(request, error)


if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port, log_level=settings.log_level.lower())
