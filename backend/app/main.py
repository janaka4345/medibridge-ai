import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from app.features.chat.agent.runtime import get_agent_runtime
from app.features.chat.router import chat_router, messages_router, threads_router
from app.features.deep_research.router import router as research_projects_router
from app.features.users.seed import ensure_dev_user
from app.shared.config import get_settings
from app.shared.db.session import SyncSessionLocal
from app.shared.exceptions import register_exception_handlers
from app.shared.health import router as health_router
from app.shared.logging import configure_logging
from app.shared.middleware import RequestIdMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    settings = get_settings()

    if settings.langsmith_tracing and settings.langsmith_api_key:
        import os

        os.environ.setdefault("LANGSMITH_TRACING", "true")
        os.environ.setdefault("LANGSMITH_API_KEY", settings.langsmith_api_key)
        os.environ.setdefault("LANGSMITH_PROJECT", settings.langsmith_project)

    db = SyncSessionLocal()
    try:
        ensure_dev_user(db)
    except OperationalError as exc:
        logger.error(
            "Database connection failed during startup. "
            "Is Postgres running? Start it with: "
            "cd database && docker compose --env-file .env.local "
            "-f docker-compose-pgvector-latest.yml up -d postgres"
        )
        raise RuntimeError("Database unavailable — cannot start API") from exc
    finally:
        db.close()

    runtime = get_agent_runtime()
    yield
    await runtime.shutdown()


def register_routes(app: FastAPI) -> None:
    app.include_router(health_router)
    app.include_router(threads_router)
    app.include_router(messages_router)
    app.include_router(chat_router)
    app.include_router(research_projects_router)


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
