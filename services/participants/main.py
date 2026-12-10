import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from common.app_exceptions import AppException
from core.settings import get_settings
from modules.health.routes import router as health_router
from modules.membership.routes.membership import router as membership_router

app = FastAPI(title="napas-participants")
app.include_router(health_router)
app.include_router(membership_router)


@app.exception_handler(AppException)
async def handle_app_exception(request: Request, error: AppException) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": {"code": error.code, "message": error.message}})


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)
