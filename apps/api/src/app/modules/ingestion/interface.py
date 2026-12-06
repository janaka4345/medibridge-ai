"""Public facade for the ingestion module (ADR-0001, ADR-0004)."""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.ingestion.application.ports import CrawlDispatcher
from app.modules.ingestion.domain.models import (
    CrawlMode,
    CrawlRun,
    CrawlRunStatus,
    DataSource,
    DuplicateCandidate,
    LegalClearanceStatus,
    ReconcileResult,
    StagedChange,
    StagedChangeReviewStatus,
    StagedChangeType,
    StagedEntityType,
    StagedItem,
    StagedItemIngestStatus,
)
from app.modules.ingestion.infrastructure.repository import sweep_stale_running_crawl_runs
from app.modules.ingestion.presentation.routes import (
    admin_router as ingestion_admin_router,
)
from app.modules.ingestion.presentation.routes import (
    internal_router as ingestion_internal_router,
)


async def sweep_stale_crawl_runs(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    stale_after_seconds: int = 1800,
    now: datetime | None = None,
) -> int:
    """Mark stale/orphaned 'running' Crawl Runs as 'failed' on API startup."""
    return await sweep_stale_running_crawl_runs(
        session_factory,
        stale_after_seconds=stale_after_seconds,
        now=now,
    )


__all__ = [
    "CrawlDispatcher",
    "CrawlMode",
    "CrawlRun",
    "CrawlRunStatus",
    "DataSource",
    "DuplicateCandidate",
    "LegalClearanceStatus",
    "ReconcileResult",
    "StagedChange",
    "StagedChangeReviewStatus",
    "StagedChangeType",
    "StagedEntityType",
    "StagedItem",
    "StagedItemIngestStatus",
    "ingestion_admin_router",
    "ingestion_internal_router",
    "sweep_stale_crawl_runs",
]
