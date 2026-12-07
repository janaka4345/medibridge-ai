from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import pytest

from crawler.config import CrawlerSettings
from crawler.worker import (
    CrawlRunExecutionError,
    CrawlRunRecord,
    DataSourceRecord,
    execute_crawl_run,
)


@dataclass
class FakeCrawlerStore:
    source: DataSourceRecord
    run: CrawlRunRecord
    status_history: list[tuple[str, str | None]] = field(default_factory=list)

    def load_crawl_run_and_source(
        self, crawl_run_id: UUID
    ) -> tuple[CrawlRunRecord, DataSourceRecord]:
        assert crawl_run_id == self.run.id
        return self.run, self.source

    def mark_run_running(self, crawl_run_id: UUID, celery_task_id: str | None) -> None:
        self.run = CrawlRunRecord(
            id=self.run.id,
            source_id=self.run.source_id,
            status="running",
            crawl_mode=self.run.crawl_mode,
        )
        self.status_history.append(("running", celery_task_id))

    def mark_run_failed(
        self, crawl_run_id: UUID, error_summary: str, *, telemetry: dict[str, Any] | None = None
    ) -> None:
        self.run = CrawlRunRecord(
            id=self.run.id,
            source_id=self.run.source_id,
            status="failed",
            crawl_mode=self.run.crawl_mode,
        )
        self.status_history.append(("failed", error_summary))

    def get_run_status(self, crawl_run_id: UUID) -> str:
        return self.run.status


def _make_source(
    *,
    legal_clearance_status: str = "approved",
    is_enabled: bool = True,
    crawl_mode: str = "fixture",
) -> DataSourceRecord:
    return DataSourceRecord(
        id=uuid4(),
        code="durdans",
        spider_name="durdans",
        entity_type="doctor_profile",
        base_url="https://www.durdans.com/our-resident-consultants/",
        legal_clearance_status=legal_clearance_status,
        is_enabled=is_enabled,
        robots_obey=False,
        crawl_delay_sec=2.5,
        crawl_mode=crawl_mode,
    )


@pytest.mark.parametrize("clearance", ["pending_review", "revoked"])
def test_unapproved_data_source_cannot_be_dispatched(clearance: str) -> None:
    source = _make_source(legal_clearance_status=clearance)
    run = CrawlRunRecord(id=uuid4(), source_id=source.id, status="queued", crawl_mode="live")
    store = FakeCrawlerStore(source=source, run=run)
    spawned: list[list[str]] = []
    reconciled: list[UUID] = []

    with pytest.raises(CrawlRunExecutionError, match="legal_clearance_status"):
        execute_crawl_run(
            run.id,
            store=store,
            settings=CrawlerSettings(app_env="dev"),
            subprocess_runner=lambda cmd: (spawned.append(cmd), 0)[1],
            reconcile_caller=lambda run_id: reconciled.append(run_id),
        )

    assert spawned == []
    assert reconciled == []
    assert store.status_history[-1][0] == "failed"


@pytest.mark.parametrize("env", ["staging", "production"])
def test_fixture_mode_is_blocked_in_staging_and_production(env: str) -> None:
    source = _make_source(legal_clearance_status="approved", crawl_mode="fixture")
    run = CrawlRunRecord(id=uuid4(), source_id=source.id, status="queued", crawl_mode="fixture")
    store = FakeCrawlerStore(source=source, run=run)
    spawned: list[list[str]] = []
    reconciled: list[UUID] = []

    with pytest.raises(CrawlRunExecutionError, match="fixture mode is forbidden"):
        execute_crawl_run(
            run.id,
            store=store,
            settings=CrawlerSettings(app_env=env),  # type: ignore[arg-type]
            subprocess_runner=lambda cmd: (spawned.append(cmd), 0)[1],
            reconcile_caller=lambda run_id: reconciled.append(run_id),
        )

    assert spawned == []
    assert reconciled == []
    assert store.status_history[-1][0] == "failed"


def test_approved_source_runs_scrapy_subprocess_and_triggers_reconcile() -> None:
    source = _make_source(legal_clearance_status="approved", is_enabled=True, crawl_mode="fixture")
    run = CrawlRunRecord(id=uuid4(), source_id=source.id, status="queued", crawl_mode="fixture")
    store = FakeCrawlerStore(source=source, run=run)
    spawned: list[list[str]] = []
    reconciled: list[UUID] = []

    def fake_runner(cmd: list[str]) -> int:
        spawned.append(cmd)
        store.run = CrawlRunRecord(
            id=run.id, source_id=source.id, status="ingested", crawl_mode="fixture"
        )
        return 0

    result = execute_crawl_run(
        run.id,
        celery_task_id="celery-task-123",
        store=store,
        settings=CrawlerSettings(app_env="local"),
        subprocess_runner=fake_runner,
        reconcile_caller=lambda run_id: reconciled.append(run_id),
    )

    assert result["status"] == "reconcile_triggered"
    assert len(spawned) == 1
    cmd = spawned[0]
    assert "crawl" in cmd
    assert "durdans" in cmd
    assert f"crawl_run_id={run.id}" in cmd
    assert "ROBOTSTXT_OBEY=False" in cmd
    assert "DOWNLOAD_DELAY=2.5" in cmd
    assert reconciled == [run.id]


def test_drift_aborted_run_skips_reconcile_callback() -> None:
    source = _make_source(legal_clearance_status="approved", is_enabled=True, crawl_mode="live")
    run = CrawlRunRecord(id=uuid4(), source_id=source.id, status="queued", crawl_mode="live")
    store = FakeCrawlerStore(source=source, run=run)
    reconciled: list[UUID] = []

    def fake_runner(cmd: list[str]) -> int:
        _ = cmd
        store.run = CrawlRunRecord(
            id=run.id, source_id=source.id, status="drift_aborted", crawl_mode="live"
        )
        return 0

    result = execute_crawl_run(
        run.id,
        store=store,
        settings=CrawlerSettings(app_env="dev"),
        subprocess_runner=fake_runner,
        reconcile_caller=lambda run_id: reconciled.append(run_id),
    )

    assert result["status"] == "drift_aborted"
    assert reconciled == []


def test_build_scrapy_command_forwards_crawl_config_overrides() -> None:
    from crawler.worker import build_scrapy_command

    source = DataSourceRecord(
        id=uuid4(),
        code="ninewells",
        spider_name="ninewells",
        entity_type="doctor_profile",
        base_url="https://www.ninewellshospital.lk/consultants-visiting-ninewells/",
        legal_clearance_status="approved",
        is_enabled=True,
        robots_obey=False,
        crawl_delay_sec=2.0,
        crawl_mode="fixture",
        crawl_config={
            "excluded_specialty_headers": ["Physiotherapist", "Dietician"],
            "pinned_ca_bundle_path": "certs/nawaloka_ca.pem",
        },
    )
    run = CrawlRunRecord(id=uuid4(), source_id=source.id, status="queued", crawl_mode="fixture")
    cmd = build_scrapy_command(run=run, source=source)
    assert "excluded_specialty_headers=Physiotherapist,Dietician" in cmd
    assert "PINNED_CA_BUNDLE_PATH=certs/nawaloka_ca.pem" in cmd
