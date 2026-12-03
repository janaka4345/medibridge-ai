import logging
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app.shared.config import get_settings
from app.shared.db.session import get_async_engine

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

CheckFn = Callable[[], Awaitable[bool]]


async def check_database() -> bool:
    try:
        engine = get_async_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.exception("Database readiness check failed")
        return False


async def check_redis() -> bool:
    settings = get_settings()
    client: Redis | None = None
    try:
        client = Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
        )
        pong = await client.ping()  # type: ignore[misc]
        return bool(pong)
    except Exception:
        logger.exception("Redis readiness check failed")
        return False
    finally:
        if client is not None:
            await client.aclose()


def get_database_checker() -> CheckFn:
    return check_database


def get_redis_checker() -> CheckFn:
    return check_redis


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(
    db_check: Annotated[CheckFn, Depends(get_database_checker)],
    redis_check: Annotated[CheckFn, Depends(get_redis_checker)],
) -> JSONResponse:
    db_ok = await db_check()
    redis_ok = await redis_check()

    checks = {
        "database": "ok" if db_ok else "error",
        "redis": "ok" if redis_ok else "error",
    }

    if db_ok and redis_ok:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready", "checks": checks},
        )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "not_ready", "checks": checks},
    )
