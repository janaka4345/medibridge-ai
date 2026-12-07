import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import psycopg


@dataclass(frozen=True, slots=True)
class DataSourceRecord:
    id: UUID
    code: str
    spider_name: str
    entity_type: str
    base_url: str
    legal_clearance_status: str
    is_enabled: bool
    robots_obey: bool
    crawl_delay_sec: float
    crawl_mode: str
    crawl_config: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CrawlRunRecord:
    id: UUID
    source_id: UUID
    status: str
    crawl_mode: str


class PostgresCrawlerStore:
    """Least-privilege PostgreSQL store connecting exclusively as crawler_writer."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def _connect(self) -> psycopg.Connection[Any]:
        return psycopg.connect(self._database_url)

    def load_crawl_run_and_source(
        self, crawl_run_id: UUID
    ) -> tuple[CrawlRunRecord, DataSourceRecord]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    cr.id, cr.source_id, cr.status, cr.crawl_mode,
                    ds.id, ds.code, ds.spider_name, ds.entity_type, ds.base_url,
                    ds.legal_clearance_status, ds.is_enabled, ds.robots_obey,
                    ds.crawl_delay_sec, ds.crawl_mode, ds.crawl_config
                FROM ingestion.crawl_runs cr
                JOIN ingestion.data_sources ds ON ds.id = cr.source_id
                WHERE cr.id = %s
                """,
                (crawl_run_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise LookupError(f"CrawlRun '{crawl_run_id}' not found")
            run = CrawlRunRecord(
                id=row[0],
                source_id=row[1],
                status=row[2],
                crawl_mode=row[3],
            )
            source = DataSourceRecord(
                id=row[4],
                code=row[5],
                spider_name=row[6],
                entity_type=row[7],
                base_url=row[8],
                legal_clearance_status=row[9],
                is_enabled=row[10],
                robots_obey=row[11],
                crawl_delay_sec=float(row[12]),
                crawl_mode=row[13],
                crawl_config=dict(row[14]) if isinstance(row[14], dict) else {},
            )
            return run, source

    def mark_run_running(self, crawl_run_id: UUID, celery_task_id: str | None) -> None:
        now = datetime.now(UTC)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ingestion.crawl_runs
                SET status = 'running',
                    celery_task_id = COALESCE(%s, celery_task_id),
                    started_at = COALESCE(started_at, %s),
                    updated_at = %s
                WHERE id = %s
                """,
                (celery_task_id, now, now, crawl_run_id),
            )
            conn.commit()

    def mark_run_failed(
        self,
        crawl_run_id: UUID,
        error_summary: str,
        *,
        telemetry: dict[str, Any] | None = None,
    ) -> None:
        now = datetime.now(UTC)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ingestion.crawl_runs
                SET status = 'failed',
                    error_summary = %s,
                    telemetry = telemetry || %s::jsonb,
                    finished_at = %s,
                    updated_at = %s
                WHERE id = %s
                """,
                (error_summary, json.dumps(telemetry or {}), now, now, crawl_run_id),
            )
            conn.commit()

    def get_run_status(self, crawl_run_id: UUID) -> str:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM ingestion.crawl_runs WHERE id = %s",
                (crawl_run_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise LookupError(f"CrawlRun '{crawl_run_id}' not found")
            return str(row[0])

    def get_previous_successful_live_count(
        self, source_id: UUID, exclude_run_id: UUID
    ) -> int | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT items_scraped
                FROM ingestion.crawl_runs
                WHERE source_id = %s
                  AND id != %s
                  AND crawl_mode = 'live'
                  AND status IN ('ingested', 'completed')
                ORDER BY finished_at DESC NULLS LAST, created_at DESC
                LIMIT 1
                """,
                (source_id, exclude_run_id),
            )
            row = cur.fetchone()
            return int(row[0]) if row is not None else None

    def upsert_staged_item(
        self,
        *,
        crawl_run_id: UUID,
        source_id: UUID,
        entity_type: str,
        external_source_key: str,
        source_url: str,
        raw_hash: str,
        payload: dict[str, Any],
        scraped_at: datetime,
    ) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ingestion.staged_items (
                    id, crawl_run_id, source_id, entity_type, external_source_key,
                    source_url, raw_hash, payload, ingest_status, scraped_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, 'raw_ingested', %s)
                ON CONFLICT (crawl_run_id, entity_type, external_source_key)
                DO UPDATE SET
                    source_url = EXCLUDED.source_url,
                    raw_hash = EXCLUDED.raw_hash,
                    payload = EXCLUDED.payload,
                    scraped_at = EXCLUDED.scraped_at
                """,
                (
                    uuid4(),
                    crawl_run_id,
                    source_id,
                    entity_type,
                    external_source_key,
                    source_url,
                    raw_hash,
                    json.dumps(payload, default=str),
                    scraped_at,
                ),
            )
            conn.commit()

    def finalize_spider_run(
        self,
        *,
        crawl_run_id: UUID,
        status: str,
        items_scraped: int,
        items_invalid: int,
        items_skipped_non_doctor: int,
        error_summary: str | None = None,
        telemetry: dict[str, Any] | None = None,
    ) -> None:
        now = datetime.now(UTC)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ingestion.crawl_runs
                SET status = %s,
                    items_scraped = %s,
                    items_invalid = %s,
                    items_skipped_non_doctor = %s,
                    error_summary = %s,
                    telemetry = telemetry || %s::jsonb,
                    finished_at = CASE
                        WHEN %s IN ('failed', 'drift_aborted') THEN %s
                        ELSE finished_at
                    END,
                    updated_at = %s
                WHERE id = %s
                """,
                (
                    status,
                    items_scraped,
                    items_invalid,
                    items_skipped_non_doctor,
                    error_summary,
                    json.dumps(telemetry or {}),
                    status,
                    now,
                    now,
                    crawl_run_id,
                ),
            )
            conn.commit()
