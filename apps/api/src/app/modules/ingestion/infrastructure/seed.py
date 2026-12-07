"""Idempotent v1 DataSource seeder (Ticket 12, ADR-0004)."""

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ingestion.domain.models import (
    CrawlMode,
    LegalClearanceStatus,
    StagedEntityType,
)
from app.modules.ingestion.infrastructure.orm import DataSourceORM


@dataclass(frozen=True, slots=True)
class V1DataSourceSeed:
    code: str
    name: str
    spider_name: str
    entity_type: StagedEntityType
    base_url: str
    crawl_delay_sec: float
    always_pending_review: bool
    legal_clearance_notes: str
    crawl_config: dict[str, Any]


V1_DATA_SOURCE_SEEDS: tuple[V1DataSourceSeed, ...] = (
    V1DataSourceSeed(
        code="durdans",
        name="Durdans Hospital Resident Consultants",
        spider_name="durdans",
        entity_type=StagedEntityType.DOCTOR_PROFILE,
        base_url="https://www.durdans.com/our-resident-consultants/",
        crawl_delay_sec=2.5,
        always_pending_review=False,
        legal_clearance_notes="First-party static resident consultants directory (GET only).",
        crawl_config={},
    ),
    V1DataSourceSeed(
        code="ninewells",
        name="Ninewells Hospital Visiting Consultants",
        spider_name="ninewells",
        entity_type=StagedEntityType.DOCTOR_PROFILE,
        base_url="https://www.ninewellshospital.lk/consultants-visiting-ninewells/",
        crawl_delay_sec=2.0,
        always_pending_review=False,
        legal_clearance_notes=(
            "First-party static visiting consultants directory; excludes frame.doc.lk iframe "
            "and 6 allied-health headings."
        ),
        crawl_config={
            "excluded_specialty_headers": [
                "Physiotherapist",
                "Dietician",
                "Nutritionist",
                "Occupational Therapist",
                "Speech & Language Therapist",
                "Breast Feeding Advisor",
            ]
        },
    ),
    V1DataSourceSeed(
        code="asiri",
        name="Asiri Health Hospital Network Branches",
        spider_name="asiri",
        entity_type=StagedEntityType.HOSPITAL_BRANCH,
        base_url="https://asirihealth.com/contact-us",
        crawl_delay_sec=2.0,
        always_pending_review=False,
        legal_clearance_notes=(
            "First-party hospital branch metadata and outbound booking links only "
            "(strictly excludes frame.doc.lk iframe)."
        ),
        crawl_config={},
    ),
    V1DataSourceSeed(
        code="nawaloka",
        name="Nawaloka Hospitals Network",
        spider_name="nawaloka",
        entity_type=StagedEntityType.HOSPITAL_BRANCH,
        base_url="https://www.nawaloka.com/",
        crawl_delay_sec=2.5,
        always_pending_review=True,
        legal_clearance_notes=(
            "Pending manual ToS review and TLS intermediate CA verification "
            "(uses pinned CA bundle certs/nawaloka_ca.pem; never disables TLS)."
        ),
        crawl_config={"pinned_ca_bundle_path": "certs/nawaloka_ca.pem"},
    ),
)


async def seed_v1_data_sources(
    session: AsyncSession,
    *,
    approve_fixture_sources: bool = False,
) -> int:
    """Idempotently seed the 4 v1 hospital DataSources.

    `nawaloka` is ALWAYS seeded as `legal_clearance_status='pending_review'` and
    `is_enabled=False` by default, even when `approve_fixture_sources=True`.
    """
    existing_codes = set((await session.execute(select(DataSourceORM.code))).scalars().all())
    created = 0
    for seed in V1_DATA_SOURCE_SEEDS:
        if seed.code in existing_codes:
            continue
        approved = approve_fixture_sources and not seed.always_pending_review
        row = DataSourceORM(
            id=uuid4(),
            code=seed.code,
            name=seed.name,
            spider_name=seed.spider_name,
            entity_type=seed.entity_type.value,
            base_url=seed.base_url,
            legal_clearance_status=(
                LegalClearanceStatus.APPROVED.value
                if approved
                else LegalClearanceStatus.PENDING_REVIEW.value
            ),
            legal_clearance_notes=seed.legal_clearance_notes,
            is_enabled=approved,
            robots_obey=False,
            crawl_delay_sec=seed.crawl_delay_sec,
            crawl_mode=CrawlMode.FIXTURE.value,
            crawl_config=dict(seed.crawl_config),
        )
        session.add(row)
        created += 1

    if created > 0:
        await session.commit()
    return created
