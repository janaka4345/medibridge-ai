import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.catalog.interface import catalog_router
from app.modules.discovery.interface import (
    discovery_router,
    register_discovery_guest_purge_hook,
    setup_discovery_checkpointer,
)
from app.modules.identity.interface import (
    identity_router,
    run_guest_purge_loop,
    validate_identity_startup_config,
)
from app.modules.ingestion.interface import (
    ingestion_admin_router,
    ingestion_internal_router,
    sweep_stale_crawl_runs,
    validate_ingestion_startup_config,
)
from app.modules.safety.interface import (
    redact_pii,
    safety_router,
    validate_safety_startup_config,
)
from app.shared.config import get_settings
from app.shared.db.session import get_async_engine, get_async_sessionmaker
from app.shared.exceptions import register_exception_handlers
from app.shared.health import router as health_router
from app.shared.logging import configure_logging
from app.shared.middleware import RequestIdMiddleware
from app.shared.runtime_config import router as runtime_config_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging(pii_redactor=redact_pii)
    settings = get_settings()
    register_discovery_guest_purge_hook(
        get_async_sessionmaker(),
        database_url=settings.database_url,
    )
    await setup_discovery_checkpointer(settings.database_url)
    if settings.app_env != "test":
        await sweep_stale_crawl_runs(
            get_async_sessionmaker(),
            stale_after_seconds=settings.crawl_run_stale_timeout_seconds,
        )
    purge_task: asyncio.Task[None] | None = None
    if settings.app_env != "test" and settings.guest_purge_interval_seconds > 0:
        purge_task = asyncio.create_task(
            run_guest_purge_loop(
                get_async_sessionmaker(),
                settings.guest_purge_interval_seconds,
            )
        )
    try:
        yield
    finally:
        if purge_task is not None:
            purge_task.cancel()
            with suppress(asyncio.CancelledError):
                await purge_task
        if get_async_engine.cache_info().currsize > 0:
            await get_async_engine().dispose()


def register_routes(app: FastAPI) -> None:
    app.include_router(health_router)
    app.include_router(runtime_config_router)
    app.include_router(identity_router)
    app.include_router(catalog_router)
    app.include_router(ingestion_admin_router)
    app.include_router(ingestion_internal_router)
    app.include_router(safety_router)
    app.include_router(discovery_router)


def create_app() -> FastAPI:
    settings = get_settings()
    validate_identity_startup_config(settings)
    validate_safety_startup_config(settings)
    validate_ingestion_startup_config(settings)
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
