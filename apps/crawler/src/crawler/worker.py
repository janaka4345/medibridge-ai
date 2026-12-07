import subprocess
import sys
from collections.abc import Callable
from typing import Any, Protocol
from uuid import UUID

import httpx

from crawler.config import CrawlerSettings, get_crawler_settings
from crawler.db import CrawlRunRecord, DataSourceRecord, PostgresCrawlerStore


class CrawlRunExecutionError(RuntimeError):
    """Raised when a crawl run fails validation or execution."""


class CrawlerStorePort(Protocol):
    def load_crawl_run_and_source(
        self, crawl_run_id: UUID
    ) -> tuple[CrawlRunRecord, DataSourceRecord]: ...

    def mark_run_running(self, crawl_run_id: UUID, celery_task_id: str | None) -> None: ...

    def mark_run_failed(
        self,
        crawl_run_id: UUID,
        error_summary: str,
        *,
        telemetry: dict[str, Any] | None = None,
    ) -> None: ...

    def get_run_status(self, crawl_run_id: UUID) -> str: ...


def _default_subprocess_runner(cmd: list[str]) -> int:
    completed = subprocess.run(cmd, check=False)
    return int(completed.returncode)


def trigger_internal_reconcile(
    crawl_run_id: UUID,
    *,
    settings: CrawlerSettings,
) -> dict[str, Any]:
    base = settings.api_base_url.rstrip("/")
    url = f"{base}/internal/ingestion/crawl-runs/{crawl_run_id}/reconcile"
    response = httpx.post(
        url,
        headers={"X-Internal-Token": settings.internal_api_token},
        timeout=settings.reconcile_timeout_seconds,
    )
    response.raise_for_status()
    return dict(response.json())


def build_scrapy_command(
    *,
    run: CrawlRunRecord,
    source: DataSourceRecord,
) -> list[str]:
    delay = max(2.0, float(source.crawl_delay_sec))
    cmd = [
        sys.executable,
        "-m",
        "scrapy",
        "crawl",
        source.spider_name,
        "-a",
        f"crawl_run_id={run.id}",
        "-a",
        f"source_id={source.id}",
        "-a",
        f"source_code={source.code}",
        "-a",
        f"crawl_mode={run.crawl_mode}",
        "-s",
        f"ROBOTSTXT_OBEY={source.robots_obey}",
        "-s",
        f"DOWNLOAD_DELAY={delay}",
        "-s",
        'ITEM_PIPELINES={"crawler.pipelines.CrawlerWriterStagingPipeline": 300}',
    ]
    excluded = source.crawl_config.get("excluded_specialty_headers")
    if isinstance(excluded, list) and excluded:
        joined = ",".join(str(item).strip() for item in excluded if str(item).strip())
        if joined:
            cmd.extend(["-a", f"excluded_specialty_headers={joined}"])
    pinned_ca = source.crawl_config.get("pinned_ca_bundle_path")
    if isinstance(pinned_ca, str) and pinned_ca.strip():
        cmd.extend(["-s", f"PINNED_CA_BUNDLE_PATH={pinned_ca.strip()}"])
    return cmd


def execute_crawl_run(
    crawl_run_id: UUID,
    *,
    celery_task_id: str | None = None,
    store: CrawlerStorePort | None = None,
    settings: CrawlerSettings | None = None,
    subprocess_runner: Callable[[list[str]], int] | None = None,
    reconcile_caller: Callable[[UUID], Any] | None = None,
) -> dict[str, Any]:
    """Execute one Crawl Run in an isolated Scrapy subprocess and trigger Phase-2 reconcile."""
    cfg = settings or get_crawler_settings()
    active_store: CrawlerStorePort = store or PostgresCrawlerStore(cfg.psycopg_database_url)
    runner = subprocess_runner or _default_subprocess_runner
    reconcile = reconcile_caller or (
        lambda run_id: trigger_internal_reconcile(run_id, settings=cfg)
    )

    run, source = active_store.load_crawl_run_and_source(crawl_run_id)

    if source.legal_clearance_status != "approved":
        msg = (
            f"Refusing to dispatch DataSource '{source.code}': "
            f"legal_clearance_status='{source.legal_clearance_status}' (must be 'approved')"
        )
        active_store.mark_run_failed(crawl_run_id, msg)
        raise CrawlRunExecutionError(msg)

    if not source.is_enabled:
        msg = f"Refusing to dispatch disabled DataSource '{source.code}'"
        active_store.mark_run_failed(crawl_run_id, msg)
        raise CrawlRunExecutionError(msg)

    if run.crawl_mode == "fixture" and cfg.app_env not in ("local", "dev", "test"):
        msg = (
            "Refusing to run crawl in fixture mode: "
            f"fixture mode is forbidden in app_env='{cfg.app_env}'"
        )
        active_store.mark_run_failed(crawl_run_id, msg)
        raise CrawlRunExecutionError(msg)

    active_store.mark_run_running(crawl_run_id, celery_task_id)

    cmd = build_scrapy_command(run=run, source=source)
    exit_code = runner(cmd)
    if exit_code != 0:
        msg = f"Scrapy spider '{source.spider_name}' exited with status {exit_code}"
        active_store.mark_run_failed(
            crawl_run_id,
            msg,
            telemetry={"spider_exit_code": exit_code},
        )
        raise CrawlRunExecutionError(msg)

    final_status = active_store.get_run_status(crawl_run_id)
    if final_status in ("drift_aborted", "failed"):
        return {"crawl_run_id": str(crawl_run_id), "status": final_status}

    reconcile(crawl_run_id)
    return {"crawl_run_id": str(crawl_run_id), "status": "reconcile_triggered"}
