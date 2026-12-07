from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter, ValidationError
from scrapy.exceptions import DropItem
from scrapy.spiders import Spider

from crawler.config import get_crawler_settings
from crawler.db import PostgresCrawlerStore
from crawler.drift_guard import evaluate_drift_guard
from crawler.items import StagedItemPayload, compute_raw_hash

_ITEM_ADAPTER: TypeAdapter[StagedItemPayload] = TypeAdapter(StagedItemPayload)


class CrawlerWriterStagingPipeline:
    """Validates scraped items and writes them into ingestion.staged_items as crawler_writer."""

    def __init__(self, store: PostgresCrawlerStore | None = None) -> None:
        self._store = store
        self._items_scraped = 0
        self._items_invalid = 0

    def open_spider(self, spider: Spider) -> None:
        if self._store is None:
            settings = get_crawler_settings()
            self._store = PostgresCrawlerStore(settings.psycopg_database_url)
        self._items_scraped = 0
        self._items_invalid = 0

    def process_item(self, item: dict[str, Any], spider: Spider) -> dict[str, Any]:
        payload = dict(item)
        payload.setdefault("scraped_at", datetime.now(UTC))
        if not payload.get("raw_hash"):
            payload["raw_hash"] = compute_raw_hash(payload)

        try:
            validated = _ITEM_ADAPTER.validate_python(payload)
        except ValidationError as exc:
            self._items_invalid += 1
            raise DropItem(f"Invalid staged item payload: {exc}") from exc

        crawl_run_id_raw = getattr(spider, "crawl_run_id", None)
        source_id_raw = getattr(spider, "source_id", None)
        if crawl_run_id_raw and source_id_raw and self._store is not None:
            self._store.upsert_staged_item(
                crawl_run_id=UUID(str(crawl_run_id_raw)),
                source_id=UUID(str(source_id_raw)),
                entity_type=validated.entity_type,
                external_source_key=validated.external_source_key,
                source_url=validated.source_url,
                raw_hash=validated.raw_hash,
                payload=validated.model_dump(mode="json"),
                scraped_at=validated.scraped_at,
            )

        self._items_scraped += 1
        return validated.model_dump(mode="json")

    def close_spider(self, spider: Spider) -> None:
        crawl_run_id_raw = getattr(spider, "crawl_run_id", None)
        source_id_raw = getattr(spider, "source_id", None)
        if not crawl_run_id_raw or not source_id_raw or self._store is None:
            return

        crawl_run_id = UUID(str(crawl_run_id_raw))
        source_id = UUID(str(source_id_raw))
        crawl_mode = str(getattr(spider, "crawl_mode", "fixture"))
        skipped_non_doctor = int(getattr(spider, "items_skipped_non_doctor", 0))

        prev_count = (
            self._store.get_previous_successful_live_count(source_id, crawl_run_id)
            if crawl_mode == "live"
            else None
        )
        drift = evaluate_drift_guard(
            items_scraped=self._items_scraped,
            items_invalid=self._items_invalid,
            previous_items_scraped=prev_count,
        )
        if drift.tripped:
            self._store.finalize_spider_run(
                crawl_run_id=crawl_run_id,
                status="drift_aborted",
                items_scraped=self._items_scraped,
                items_invalid=self._items_invalid,
                items_skipped_non_doctor=skipped_non_doctor,
                error_summary=f"Schema-drift guard tripped: {drift.reason}",
                telemetry={"drift_reason": drift.reason, "drift_details": drift.details},
            )
            return

        self._store.finalize_spider_run(
            crawl_run_id=crawl_run_id,
            status="ingested",
            items_scraped=self._items_scraped,
            items_invalid=self._items_invalid,
            items_skipped_non_doctor=skipped_non_doctor,
            telemetry={"drift_details": drift.details},
        )
