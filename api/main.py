from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from api.app.config import settings
from api.app.logging import setup_logging, get_logger
from api.app.routers import auth_router, files_router
from api.app.services import cache_service, rabbitmq_service, jwt_service
from api.app.init_db import init_db

setup_logging(settings.log_level, settings.log_format)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("api_starting")
    await init_db()
    await cache_service.connect()
    jwt_service.redis = cache_service.redis
    await rabbitmq_service.connect()
    yield
    logger.info("api_shutting_down")
    await cache_service.disconnect()
    await rabbitmq_service.disconnect()


app = FastAPI(
    title="File Converter API",
    description="Image to PDF conversion service",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(files_router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    output = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    
    output["components"]["securitySchemes"] = {
        "Bearer": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Bearer token with JWT"
        }
    }
    
    for path, methods in output["paths"].items():
        if "/files" in path:
            for method, operation in methods.items():
                if isinstance(operation, dict):
                    operation["security"] = [{"Bearer": []}]
    
    app.openapi_schema = output
    return app.openapi_schema


app.openapi = custom_openapi

