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
from app.modules.ingestion.infrastructure.reconciler import IngestionReconciler
from app.modules.ingestion.infrastructure.repository import (
    list_orphaned_ingested_crawl_run_ids,
    sweep_stale_running_crawl_runs,
)
from app.modules.ingestion.infrastructure.seed import seed_v1_data_sources
from app.modules.ingestion.presentation.catalog_gateway import CatalogInterfaceGateway
from app.modules.ingestion.presentation.routes import (
    admin_router as ingestion_admin_router,
)
from app.modules.ingestion.presentation.routes import (
    internal_router as ingestion_internal_router,
)
from app.shared.config import Settings

_INSECURE_DEFAULT_INTERNAL_TOKEN = "local-dev-insecure-internal-api-token-change-me"


def validate_ingestion_startup_config(settings: Settings) -> None:
    """Fail closed at startup if internal_api_token is missing or default outside local/test."""
    if settings.app_env in ("local", "test"):
        return
    token = settings.internal_api_token.strip()
    if not token or token == _INSECURE_DEFAULT_INTERNAL_TOKEN:
        raise RuntimeError(
            "INTERNAL_API_TOKEN must be set to a non-default secret outside local/test environments"
        )


async def sweep_stale_crawl_runs(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    stale_after_seconds: int = 1800,
    now: datetime | None = None,
) -> int:
    """Sweep stale running/reconciling runs to failed and reconcile orphaned ingested runs."""
    swept = await sweep_stale_running_crawl_runs(
        session_factory,
        stale_after_seconds=stale_after_seconds,
        now=now,
    )
    orphaned_ids = await list_orphaned_ingested_crawl_run_ids(session_factory)
    for run_id in orphaned_ids:
        async with session_factory() as session:
            await IngestionReconciler(
                session, CatalogInterfaceGateway(session)
            ).reconcile_crawl_run(run_id)
    return swept + len(orphaned_ids)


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
    "seed_v1_data_sources",
    "sweep_stale_crawl_runs",
    "validate_ingestion_startup_config",
]
