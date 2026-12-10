import uvicorn
from fastapi import FastAPI

from core.settings import get_settings
from modules.health.routes import router as health_router
from modules.ingress.routes.messages import router as ingress_router

settings = get_settings()
app = FastAPI(title=settings.app_name, debug=settings.debug)
app.include_router(health_router)
app.include_router(ingress_router)


if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port, log_level=settings.log_level.lower())
