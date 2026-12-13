import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.settings import get_settings
from modules.health.routes import router as health_router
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


@app.exception_handler(AppException)
async def application_error(request: Request, error: AppException) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": {"code": error.code, "message": error.message}})


if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port, log_level=settings.log_level.lower())
