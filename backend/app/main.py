from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import get_settings
from app.core.errors import AppError, app_error_handler
from app.infrastructure.database.engine import close_database
from app.modules.identity.routes import router as identity_router, user_router
from app.modules.workflows.routes import jobs_router, router as workflows_router
from app.modules.notifications.routes import router as notifications_router
from app.api.metrics import record_request, router as metrics_router
from app.modules.admin.routes import router as admin_router
from app.core.logging import configure_logging
from app.modules.webhooks.routes import router as webhooks_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_database()


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )
    application.middleware("http")(record_request)
    application.add_exception_handler(AppError, app_error_handler)
    application.include_router(health_router)
    application.include_router(identity_router)
    application.include_router(user_router)
    application.include_router(workflows_router)
    application.include_router(jobs_router)
    application.include_router(notifications_router)
    application.include_router(metrics_router)
    application.include_router(admin_router)
    application.include_router(webhooks_router)
    return application


app = create_app()
