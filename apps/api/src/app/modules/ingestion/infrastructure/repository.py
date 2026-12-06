from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import and_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.ingestion.domain.errors import (
    CrawlRunNotFoundError,
    DataSourceNotFoundError,
    DuplicateDataSourceError,
    StagedChangeNotFoundError,
)
from app.modules.ingestion.domain.models import (
    CrawlMode,
    CrawlRun,
    CrawlRunStatus,
    DataSource,
    DuplicateCandidate,
    LegalClearanceStatus,
    StagedChange,
    StagedChangeReviewStatus,
    StagedChangeType,
    StagedEntityType,
    StagedItem,
    StagedItemIngestStatus,
)
from app.modules.ingestion.infrastructure.orm import (
    CrawlRunORM,
    DataSourceORM,
    StagedChangeORM,
    StagedItemORM,
)


def _to_data_source(row: DataSourceORM) -> DataSource:
    return DataSource(
        id=row.id,
        code=row.code,
        name=row.name,
        spider_name=row.spider_name,
        entity_type=StagedEntityType(row.entity_type),
        base_url=row.base_url,
        legal_clearance_status=LegalClearanceStatus(row.legal_clearance_status),
        legal_clearance_notes=row.legal_clearance_notes,
        is_enabled=row.is_enabled,
        robots_obey=row.robots_obey,
        crawl_delay_sec=float(row.crawl_delay_sec),
        crawl_mode=CrawlMode(row.crawl_mode),
        crawl_config=dict(row.crawl_config or {}),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_crawl_run(row: CrawlRunORM) -> CrawlRun:
    return CrawlRun(
        id=row.id,
        source_id=row.source_id,
        status=CrawlRunStatus(row.status),
        crawl_mode=CrawlMode(row.crawl_mode),
        triggered_by_user_id=row.triggered_by_user_id,
        celery_task_id=row.celery_task_id,
        items_scraped=row.items_scraped,
        items_invalid=row.items_invalid,
        items_skipped_non_doctor=row.items_skipped_non_doctor,
        items_suppressed_opt_out=row.items_suppressed_opt_out,
        items_unchanged_heartbeat=row.items_unchanged_heartbeat,
        staged_changes_created=row.staged_changes_created,
        error_summary=row.error_summary,
        telemetry=dict(row.telemetry or {}),
        started_at=row.started_at,
        finished_at=row.finished_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_staged_item(row: StagedItemORM) -> StagedItem:
    return StagedItem(
        id=row.id,
        crawl_run_id=row.crawl_run_id,
        source_id=row.source_id,
        entity_type=StagedEntityType(row.entity_type),
        external_source_key=row.external_source_key,
        source_url=row.source_url,
        raw_hash=row.raw_hash,
        payload=dict(row.payload or {}),
        ingest_status=StagedItemIngestStatus(row.ingest_status),
        scraped_at=row.scraped_at,
        created_at=row.created_at,
    )


def _to_staged_change(row: StagedChangeORM) -> StagedChange:
    raw_candidates = list(row.duplicate_candidates or [])
    candidates = tuple(
        DuplicateCandidate(
            doctor_id=UUID(str(item["doctor_id"])),
            canonical_name=str(item.get("canonical_name", "")),
            similarity=float(item.get("similarity", 0.0)),
        )
        for item in raw_candidates
        if isinstance(item, dict) and "doctor_id" in item
    )
    return StagedChange(
        id=row.id,
        crawl_run_id=row.crawl_run_id,
        staged_item_id=row.staged_item_id,
        source_id=row.source_id,
        entity_type=StagedEntityType(row.entity_type),
        external_source_key=row.external_source_key,
        change_type=StagedChangeType(row.change_type),
        matched_entity_id=row.matched_entity_id,
        match_method=row.match_method,
        duplicate_candidate_ids=tuple(c.doctor_id for c in candidates),
        duplicate_candidates=candidates,
        proposed_payload=dict(row.proposed_payload or {}),
        diff_fields=dict(row.diff_fields or {}),
        resolved_specialty_codes=tuple(str(c) for c in (row.resolved_specialty_codes or [])),
        unmapped_specialty_labels=tuple(str(lbl) for lbl in (row.unmapped_specialty_labels or [])),
        review_status=StagedChangeReviewStatus(row.review_status),
        reviewed_by_user_id=row.reviewed_by_user_id,
        reviewed_at=row.reviewed_at,
        review_reason=row.review_reason,
        applied_entity_id=row.applied_entity_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class IngestionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Data Sources
    # ------------------------------------------------------------------

    async def list_data_sources(self) -> list[DataSource]:
        rows = (
            (await self._session.execute(select(DataSourceORM).order_by(DataSourceORM.code.asc())))
            .scalars()
            .all()
        )
        return [_to_data_source(r) for r in rows]

    async def get_data_source_by_id(self, source_id: UUID) -> DataSource | None:
        row = await self._session.get(DataSourceORM, source_id)
        return _to_data_source(row) if row is not None else None

    async def create_data_source(
        self,
        *,
        code: str,
        name: str,
        spider_name: str,
        entity_type: StagedEntityType,
        base_url: str,
        legal_clearance_status: LegalClearanceStatus = LegalClearanceStatus.PENDING_REVIEW,
        legal_clearance_notes: str | None = None,
        is_enabled: bool = False,
        robots_obey: bool = False,
        crawl_delay_sec: float = 2.0,
        crawl_mode: CrawlMode = CrawlMode.FIXTURE,
        crawl_config: dict[str, Any] | None = None,
    ) -> DataSource:
        row = DataSourceORM(
            id=uuid4(),
            code=code.strip().lower(),
            name=name.strip(),
            spider_name=spider_name.strip(),
            entity_type=entity_type.value,
            base_url=base_url.strip(),
            legal_clearance_status=legal_clearance_status.value,
            legal_clearance_notes=legal_clearance_notes,
            is_enabled=is_enabled,
            robots_obey=robots_obey,
            crawl_delay_sec=max(2.0, float(crawl_delay_sec)),
            crawl_mode=crawl_mode.value,
            crawl_config=dict(crawl_config or {}),
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateDataSourceError(f"DataSource code '{code}' already exists") from exc
        await self._session.commit()
        await self._session.refresh(row)
        return _to_data_source(row)

    async def update_data_source(
        self,
        source_id: UUID,
        *,
        updates: dict[str, Any],
    ) -> DataSource:
        row = await self._session.get(DataSourceORM, source_id)
        if row is None:
            raise DataSourceNotFoundError(f"DataSource '{source_id}' not found")
        for field_name, val in updates.items():
            if val is None and field_name not in {"legal_clearance_notes"}:
                continue
            if field_name == "crawl_delay_sec" and val is not None:
                row.crawl_delay_sec = max(2.0, float(val))
            elif val is not None and hasattr(val, "value"):
                setattr(row, field_name, val.value)
            elif hasattr(row, field_name):
                setattr(row, field_name, val)
        await self._session.commit()
        await self._session.refresh(row)
        return _to_data_source(row)

    # ------------------------------------------------------------------
    # Crawl Runs
    # ------------------------------------------------------------------

    async def list_crawl_runs(
        self,
        *,
        source_id: UUID | None = None,
        status: CrawlRunStatus | None = None,
        limit: int = 50,
    ) -> list[CrawlRun]:
        stmt = select(CrawlRunORM).order_by(CrawlRunORM.created_at.desc()).limit(limit)
        if source_id is not None:
            stmt = stmt.where(CrawlRunORM.source_id == source_id)
        if status is not None:
            stmt = stmt.where(CrawlRunORM.status == status.value)
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_crawl_run(r) for r in rows]

    async def get_crawl_run_by_id(self, crawl_run_id: UUID) -> CrawlRun | None:
        row = await self._session.get(CrawlRunORM, crawl_run_id)
        return _to_crawl_run(row) if row is not None else None

    async def create_crawl_run(
        self,
        *,
        source_id: UUID,
        crawl_mode: CrawlMode,
        triggered_by_user_id: UUID | None,
    ) -> CrawlRun:
        row = CrawlRunORM(
            id=uuid4(),
            source_id=source_id,
            status=CrawlRunStatus.QUEUED.value,
            crawl_mode=crawl_mode.value,
            triggered_by_user_id=triggered_by_user_id,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return _to_crawl_run(row)

    async def set_crawl_run_task_id(self, crawl_run_id: UUID, celery_task_id: str) -> CrawlRun:
        row = await self._session.get(CrawlRunORM, crawl_run_id)
        if row is None:
            raise CrawlRunNotFoundError(f"CrawlRun '{crawl_run_id}' not found")
        row.celery_task_id = celery_task_id
        await self._session.commit()
        await self._session.refresh(row)
        return _to_crawl_run(row)

    async def update_crawl_run_status(
        self,
        crawl_run_id: UUID,
        *,
        status: CrawlRunStatus,
        items_suppressed_opt_out: int | None = None,
        items_unchanged_heartbeat: int | None = None,
        staged_changes_created: int | None = None,
        error_summary: str | None = None,
        finished_at: datetime | None = None,
    ) -> CrawlRun:
        row = await self._session.get(CrawlRunORM, crawl_run_id)
        if row is None:
            raise CrawlRunNotFoundError(f"CrawlRun '{crawl_run_id}' not found")
        row.status = status.value
        if items_suppressed_opt_out is not None:
            row.items_suppressed_opt_out = items_suppressed_opt_out
        if items_unchanged_heartbeat is not None:
            row.items_unchanged_heartbeat = items_unchanged_heartbeat
        if staged_changes_created is not None:
            row.staged_changes_created = staged_changes_created
        if error_summary is not None:
            row.error_summary = error_summary
        if finished_at is not None:
            row.finished_at = finished_at
        await self._session.commit()
        await self._session.refresh(row)
        return _to_crawl_run(row)

    # ------------------------------------------------------------------
    # Staged Items & Staged Changes
    # ------------------------------------------------------------------

    async def list_raw_staged_items(self, crawl_run_id: UUID) -> list[StagedItem]:
        rows = (
            (
                await self._session.execute(
                    select(StagedItemORM)
                    .where(
                        and_(
                            StagedItemORM.crawl_run_id == crawl_run_id,
                            StagedItemORM.ingest_status
                            == StagedItemIngestStatus.RAW_INGESTED.value,
                        )
                    )
                    .order_by(StagedItemORM.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        return [_to_staged_item(r) for r in rows]

    async def mark_staged_item_status(
        self, staged_item_id: UUID, status: StagedItemIngestStatus
    ) -> None:
        await self._session.execute(
            update(StagedItemORM)
            .where(StagedItemORM.id == staged_item_id)
            .values(ingest_status=status.value)
        )
        await self._session.flush()

    async def create_staged_change(
        self,
        *,
        crawl_run_id: UUID,
        staged_item_id: UUID,
        source_id: UUID,
        entity_type: StagedEntityType,
        external_source_key: str,
        change_type: StagedChangeType,
        matched_entity_id: UUID | None,
        match_method: str | None,
        duplicate_candidates: list[dict[str, Any]],
        proposed_payload: dict[str, Any],
        diff_fields: dict[str, dict[str, Any]],
        resolved_specialty_codes: list[str],
        unmapped_specialty_labels: list[str],
    ) -> StagedChange:
        row = StagedChangeORM(
            id=uuid4(),
            crawl_run_id=crawl_run_id,
            staged_item_id=staged_item_id,
            source_id=source_id,
            entity_type=entity_type.value,
            external_source_key=external_source_key,
            change_type=change_type.value,
            matched_entity_id=matched_entity_id,
            match_method=match_method,
            duplicate_candidates=duplicate_candidates,
            proposed_payload=proposed_payload,
            diff_fields=diff_fields,
            resolved_specialty_codes=resolved_specialty_codes,
            unmapped_specialty_labels=unmapped_specialty_labels,
            review_status=StagedChangeReviewStatus.PENDING.value,
        )
        self._session.add(row)
        await self._session.flush()
        return _to_staged_change(row)

    async def list_staged_changes(
        self,
        *,
        review_status: StagedChangeReviewStatus | None = None,
        crawl_run_id: UUID | None = None,
        source_id: UUID | None = None,
        limit: int = 100,
    ) -> list[StagedChange]:
        stmt = select(StagedChangeORM).order_by(StagedChangeORM.created_at.desc()).limit(limit)
        if review_status is not None:
            stmt = stmt.where(StagedChangeORM.review_status == review_status.value)
        if crawl_run_id is not None:
            stmt = stmt.where(StagedChangeORM.crawl_run_id == crawl_run_id)
        if source_id is not None:
            stmt = stmt.where(StagedChangeORM.source_id == source_id)
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_staged_change(r) for r in rows]

    async def get_staged_change_by_id(self, change_id: UUID) -> StagedChange | None:
        row = await self._session.get(StagedChangeORM, change_id)
        return _to_staged_change(row) if row is not None else None

    async def mark_staged_change_reviewed(
        self,
        change_id: UUID,
        *,
        review_status: StagedChangeReviewStatus,
        reviewed_by_user_id: UUID,
        review_reason: str,
        applied_entity_id: UUID | None = None,
    ) -> StagedChange:
        row = await self._session.get(StagedChangeORM, change_id)
        if row is None:
            raise StagedChangeNotFoundError(f"StagedChange '{change_id}' not found")
        row.review_status = review_status.value
        row.reviewed_by_user_id = reviewed_by_user_id
        row.reviewed_at = datetime.now(UTC)
        row.review_reason = review_reason
        if applied_entity_id is not None:
            row.applied_entity_id = applied_entity_id
        await self._session.commit()
        await self._session.refresh(row)
        return _to_staged_change(row)


async def sweep_stale_running_crawl_runs(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    stale_after_seconds: int = 1800,
    now: datetime | None = None,
) -> int:
    """Mark stale/orphaned 'running'/'reconciling' Crawl Runs as 'failed' on API startup."""
    current = now or datetime.now(UTC)
    cutoff = current - timedelta(seconds=stale_after_seconds)
    async with session_factory() as session:
        result = await session.execute(
            update(CrawlRunORM)
            .where(
                and_(
                    CrawlRunORM.status.in_(
                        (CrawlRunStatus.RUNNING.value, CrawlRunStatus.RECONCILING.value)
                    ),
                    CrawlRunORM.updated_at < cutoff,
                )
            )
            .values(
                status=CrawlRunStatus.FAILED.value,
                error_summary="Marked failed by startup crash sweep: stale running crawl run",
                finished_at=current,
                updated_at=current,
            )
        )
        await session.commit()
        return int(getattr(result, "rowcount", 0) or 0)


async def list_orphaned_ingested_crawl_run_ids(
    session_factory: async_sessionmaker[AsyncSession],
) -> list[UUID]:
    """Return Crawl Run IDs stuck in 'ingested' after a missed internal reconcile callback."""
    async with session_factory() as session:
        rows = (
            (
                await session.execute(
                    select(CrawlRunORM.id)
                    .where(CrawlRunORM.status == CrawlRunStatus.INGESTED.value)
                    .order_by(CrawlRunORM.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        return list(rows)
