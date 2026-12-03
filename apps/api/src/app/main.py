from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.shared.config import get_settings
from app.shared.db.session import get_async_engine
from app.shared.exceptions import register_exception_handlers
from app.shared.health import router as health_router
from app.shared.logging import configure_logging
from app.shared.middleware import RequestIdMiddleware
from app.shared.runtime_config import router as runtime_config_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    yield
    if get_async_engine.cache_info().currsize > 0:
        await get_async_engine().dispose()


def register_routes(app: FastAPI) -> None:
    app.include_router(health_router)
    app.include_router(runtime_config_router)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    register_routes(app)
    return app


app = create_app()
