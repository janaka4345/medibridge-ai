"""Offline (--disable-socket) contract tests for the 4 v1 spiders and staging pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import TypeAdapter
from scrapy.exceptions import DropItem
from scrapy.http import HtmlResponse

from crawler.items import DoctorProfileItem, HospitalBranchItem, StagedItemPayload
from crawler.middlewares import is_denylisted_url
from crawler.pipelines import CrawlerWriterStagingPipeline
from crawler.scrapy_project.spiders.asiri import AsiriSpider
from crawler.scrapy_project.spiders.durdans import DurdansSpider
from crawler.scrapy_project.spiders.nawaloka import NawalokaSpider
from crawler.scrapy_project.spiders.ninewells import (
    DEFAULT_EXCLUDED_SPECIALTY_HEADERS,
    NinewellsSpider,
)

_ITEM_ADAPTER: TypeAdapter[StagedItemPayload] = TypeAdapter(StagedItemPayload)


@dataclass
class FakeStagingStore:
    previous_live_count: int | None = None
    upserted_items: list[dict[str, Any]] = field(default_factory=list)
    finalized_runs: list[dict[str, Any]] = field(default_factory=list)

    def get_previous_successful_live_count(
        self, source_id: UUID, exclude_run_id: UUID
    ) -> int | None:
        _ = (source_id, exclude_run_id)
        return self.previous_live_count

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
        self.upserted_items.append(
            {
                "crawl_run_id": crawl_run_id,
                "source_id": source_id,
                "entity_type": entity_type,
                "external_source_key": external_source_key,
                "source_url": source_url,
                "raw_hash": raw_hash,
                "payload": payload,
                "scraped_at": scraped_at,
            }
        )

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
        self.finalized_runs.append(
            {
                "crawl_run_id": crawl_run_id,
                "status": status,
                "items_scraped": items_scraped,
                "items_invalid": items_invalid,
                "items_skipped_non_doctor": items_skipped_non_doctor,
                "error_summary": error_summary,
                "telemetry": telemetry,
            }
        )


def test_durdans_spider_contract_extracts_normalized_resident_consultants() -> None:
    spider = DurdansSpider(crawl_mode="fixture")
    response = spider.make_fixture_response("our-resident-consultants.html")
    raw_items = list(spider.parse(response))

    assert len(raw_items) == 6
    validated = [_ITEM_ADAPTER.validate_python(item) for item in raw_items]
    assert all(isinstance(item, DoctorProfileItem) for item in validated)

    by_key = {
        item.external_source_key: item for item in validated if isinstance(item, DoctorProfileItem)
    }
    assert "dr-s-k-perera" in by_key
    perera = by_key["dr-s-k-perera"]
    assert perera.title == "Dr."
    assert perera.canonical_name == "S.K. Perera"
    assert perera.normalized_name == "s k perera"
    assert perera.qualifications_list == ["MBBS", "MD", "MRCP"]
    assert perera.raw_specialty_labels == ["Cardiology"]
    assert perera.hospital_name == "Durdans Hospital"
    assert perera.branch_name == "Colombo 03"
    assert perera.booking_url == "https://www.durdans.com/appointments/"

    # Card without dedicated profile URL falls back to deterministic normalized_name slug
    assert "r-jayawardena" in by_key
    jayawardena = by_key["r-jayawardena"]
    assert jayawardena.canonical_name == "R. Jayawardena"
    assert jayawardena.qualifications_list == ["MBBS", "MD", "DCH"]

    # Prof. (Mrs.) title normalization
    silva = by_key["prof-n-m-silva"]
    assert silva.title == "Prof. (Mrs.)"
    assert silva.canonical_name == "N.M. Silva"

    # Unmapped specialty label is preserved verbatim (never coerced)
    electrophys = by_key["dr-t-wickramasinghe"]
    assert electrophys.raw_specialty_labels == ["Interventional Electrophysiology"]

    # Determinism: re-parsing produces identical raw_hash and external_source_key
    second_pass = list(spider.parse(response))
    assert [i["external_source_key"] for i in raw_items] == [
        i["external_source_key"] for i in second_pass
    ]
    assert [i["raw_hash"] for i in raw_items] == [i["raw_hash"] for i in second_pass]


def test_ninewells_spider_contract_filters_6_allied_health_headings_and_disambiguates() -> None:
    assert len(DEFAULT_EXCLUDED_SPECIALTY_HEADERS) == 6
    spider = NinewellsSpider(crawl_mode="fixture")
    response = spider.make_fixture_response("consultants-visiting-ninewells.html")
    raw_items = list(spider.parse(response))

    # 8 medical consultants across 4 headings; 7 allied-health across 6 excluded headings
    assert len(raw_items) == 8
    assert spider.items_skipped_non_doctor == 7

    validated = [_ITEM_ADAPTER.validate_python(item) for item in raw_items]
    doctors = [item for item in validated if isinstance(item, DoctorProfileItem)]
    assert len(doctors) == 8

    # Ensure zero allied-health labels leaked through
    emitted_labels = {lbl.lower() for d in doctors for lbl in d.raw_specialty_labels}
    assert emitted_labels.isdisjoint(DEFAULT_EXCLUDED_SPECIALTY_HEADERS)

    # Same-page collision ("Dr. W. SUNIL FERNANDO" under two specialties) gets disambiguated keys
    fernando_keys = sorted(
        d.external_source_key for d in doctors if d.normalized_name == "w sunil fernando"
    )
    assert fernando_keys == [
        "w-sunil-fernando--consultant-cardiologist",
        "w-sunil-fernando--consultant-obstetrician-and-gynaecologist",
    ]

    # Booking URL must stay first-party, never frame.doc.lk
    for doctor in doctors:
        assert doctor.booking_url is not None
        assert not is_denylisted_url(doctor.booking_url)
        assert "ninewellshospital.lk" in doctor.booking_url


def test_asiri_spider_contract_extracts_hospital_branches_and_excludes_doc990_iframe() -> None:
    spider = AsiriSpider(crawl_mode="fixture")
    response = spider.make_fixture_response("contact-us.html")
    raw_items = list(spider.parse(response))

    assert len(raw_items) == 6
    validated = [_ITEM_ADAPTER.validate_python(item) for item in raw_items]
    branches = [item for item in validated if isinstance(item, HospitalBranchItem)]
    assert len(branches) == 6

    keys = {b.external_source_key for b in branches}
    assert keys == {
        "asiri-central",
        "asiri-surgical",
        "asiri-medical",
        "asiri-kandy",
        "asiri-galle",
        "asiri-matara",
    }

    central = next(b for b in branches if b.external_source_key == "asiri-central")
    assert central.hospital_name == "Asiri Central Hospital"
    assert central.branch_name == "Central"
    assert central.city == "Colombo"
    assert central.district == "Colombo"
    assert "Heart Centre" in central.centres_of_excellence
    assert central.default_booking_url == "https://asirihealth.com/doctor-appointment"

    for branch in branches:
        assert branch.default_booking_url is not None
        assert not is_denylisted_url(branch.default_booking_url)
        assert branch.website_url is not None
        assert not is_denylisted_url(branch.website_url)


def test_nawaloka_spider_contract_uses_strict_tls_and_extracts_branches() -> None:
    spider = NawalokaSpider(crawl_mode="fixture")
    assert spider.custom_settings is not None
    assert (
        spider.custom_settings["DOWNLOADER_CLIENTCONTEXTFACTORY"]
        == "crawler.tls.PinnedCABundleContextFactory"
    )
    assert spider.custom_settings["PINNED_CA_BUNDLE_PATH"] == "certs/nawaloka_ca.pem"

    response = spider.make_fixture_response("index.html")
    raw_items = list(spider.parse(response))

    assert len(raw_items) == 3
    validated = [_ITEM_ADAPTER.validate_python(item) for item in raw_items]
    branches = [item for item in validated if isinstance(item, HospitalBranchItem)]
    assert len(branches) == 3

    keys = {b.external_source_key for b in branches}
    assert keys == {"nawaloka-colombo", "nawaloka-negombo", "nawaloka-gampaha"}
    for branch in branches:
        assert branch.default_booking_url == "https://www.nawaloka.com/channeling"
        assert not is_denylisted_url(branch.default_booking_url)


@pytest.mark.parametrize(
    "spider_cls",
    [DurdansSpider, NinewellsSpider, AsiriSpider, NawalokaSpider],
)
def test_all_v1_spiders_emit_file_requests_in_fixture_mode(spider_cls: type[Any]) -> None:
    spider = spider_cls(crawl_mode="fixture")
    requests = spider.build_start_requests()
    assert len(requests) >= 1
    for req in requests:
        assert req.url.startswith("file://")
        assert req.meta["canonical_source_url"].startswith("https://")


def test_pipeline_stages_valid_fixture_items_and_marks_ingested() -> None:
    run_id = uuid4()
    source_id = uuid4()
    spider = NinewellsSpider(
        crawl_run_id=str(run_id),
        source_id=str(source_id),
        source_code="ninewells",
        crawl_mode="fixture",
    )
    store = FakeStagingStore()
    pipeline = CrawlerWriterStagingPipeline(store=store)  # type: ignore[arg-type]
    pipeline.open_spider(spider)

    response = spider.make_fixture_response("consultants-visiting-ninewells.html")
    for item in spider.parse(response):
        pipeline.process_item(item, spider)
    pipeline.close_spider(spider)

    assert len(store.upserted_items) == 8
    assert len(store.finalized_runs) == 1
    finalized = store.finalized_runs[0]
    assert finalized["status"] == "ingested"
    assert finalized["items_scraped"] == 8
    assert finalized["items_invalid"] == 0
    assert finalized["items_skipped_non_doctor"] == 7


def test_pipeline_drift_guard_aborts_on_zero_items() -> None:
    run_id = uuid4()
    source_id = uuid4()
    spider = DurdansSpider(
        crawl_run_id=str(run_id),
        source_id=str(source_id),
        source_code="durdans",
        crawl_mode="live",
    )
    store = FakeStagingStore(previous_live_count=20)
    pipeline = CrawlerWriterStagingPipeline(store=store)  # type: ignore[arg-type]
    pipeline.open_spider(spider)

    empty_response = HtmlResponse(
        url="https://www.durdans.com/our-resident-consultants/",
        body=b"<html><body><div>No cards</div></body></html>",
        encoding="utf-8",
    )
    for item in spider.parse(empty_response):
        pipeline.process_item(item, spider)
    pipeline.close_spider(spider)

    assert store.finalized_runs[0]["status"] == "drift_aborted"
    assert store.finalized_runs[0]["telemetry"]["drift_reason"] == "zero_items_scraped"


def test_pipeline_drift_guard_aborts_on_gt_50pct_volume_drop() -> None:
    run_id = uuid4()
    source_id = uuid4()
    spider = DurdansSpider(
        crawl_run_id=str(run_id),
        source_id=str(source_id),
        source_code="durdans",
        crawl_mode="live",
    )
    # Previous live run had 20 items; fixture yields 6 -> 70% drop (>50%)
    store = FakeStagingStore(previous_live_count=20)
    pipeline = CrawlerWriterStagingPipeline(store=store)  # type: ignore[arg-type]
    pipeline.open_spider(spider)

    response = spider.make_fixture_response("our-resident-consultants.html")
    for item in spider.parse(response):
        pipeline.process_item(item, spider)
    pipeline.close_spider(spider)

    assert store.finalized_runs[0]["status"] == "drift_aborted"
    assert store.finalized_runs[0]["telemetry"]["drift_reason"] == "volume_drop_exceeded"


def test_pipeline_drift_guard_aborts_on_gt_20pct_invalid_items() -> None:
    run_id = uuid4()
    source_id = uuid4()
    spider = DurdansSpider(
        crawl_run_id=str(run_id),
        source_id=str(source_id),
        source_code="durdans",
        crawl_mode="fixture",
    )
    store = FakeStagingStore()
    pipeline = CrawlerWriterStagingPipeline(store=store)  # type: ignore[arg-type]
    pipeline.open_spider(spider)

    response = spider.make_fixture_response("our-resident-consultants.html")
    valid_items = list(spider.parse(response))[:3]
    for item in valid_items:
        pipeline.process_item(item, spider)

    # Feed 2 invalid items (missing required raw_specialty_labels) -> 2/5 = 40% invalid (>20%)
    for _ in range(2):
        with pytest.raises(DropItem):
            pipeline.process_item(
                {"entity_type": "doctor_profile", "source_code": "durdans"}, spider
            )

    pipeline.close_spider(spider)

    assert store.finalized_runs[0]["status"] == "drift_aborted"
    assert store.finalized_runs[0]["items_scraped"] == 3
    assert store.finalized_runs[0]["items_invalid"] == 2
    assert store.finalized_runs[0]["telemetry"]["drift_reason"] == "invalid_ratio_exceeded"
