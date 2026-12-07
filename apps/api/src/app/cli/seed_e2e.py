"""Fail-closed deterministic fixture seeder for local and test environments only."""

import asyncio
import sys
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import (
    DOCTOR_ANOMA_ID,
    DOCTOR_DILSHAN_ID,
    DOCTOR_KASUN_ID,
    DOCTOR_NIMALI_ID,
    DOCTOR_RUWAN_ID,
    HOSPITAL_ASIRI_CENTRAL_ID,
    HOSPITAL_ASIRI_KANDY_ID,
    HOSPITAL_DURDANS_ID,
    HOSPITAL_NINEWELLS_ID,
    seed_e2e_catalog_fixtures,
)
from app.modules.identity.interface import Role, ensure_user_role
from app.modules.ingestion.interface import seed_v1_data_sources
from app.modules.safety.interface import seed_dev_clinical_ruleset
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_engine, get_async_sessionmaker

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

ALLOWED_E2E_SEED_ENVS = frozenset({"local", "test"})
E2E_CATALOG_ADMIN_CLERK_ID = "e2e_catalog_admin"
E2E_CLINICAL_REVIEWER_1_CLERK_ID = "e2e_clinical_reviewer_1"
E2E_CLINICAL_REVIEWER_2_CLERK_ID = "e2e_clinical_reviewer_2"
E2E_PLATFORM_OPERATOR_CLERK_ID = "e2e_platform_operator"

__all__ = [
    "ALLOWED_E2E_SEED_ENVS",
    "DOCTOR_ANOMA_ID",
    "DOCTOR_DILSHAN_ID",
    "DOCTOR_KASUN_ID",
    "DOCTOR_NIMALI_ID",
    "DOCTOR_RUWAN_ID",
    "E2E_CATALOG_ADMIN_CLERK_ID",
    "E2E_CLINICAL_REVIEWER_1_CLERK_ID",
    "E2E_CLINICAL_REVIEWER_2_CLERK_ID",
    "E2E_PLATFORM_OPERATOR_CLERK_ID",
    "HOSPITAL_ASIRI_CENTRAL_ID",
    "HOSPITAL_ASIRI_KANDY_ID",
    "HOSPITAL_DURDANS_ID",
    "HOSPITAL_NINEWELLS_ID",
    "assert_e2e_seed_allowed",
    "main",
    "seed_e2e_fixtures",
]


def assert_e2e_seed_allowed(settings: Settings) -> None:
    """Fail closed if APP_ENV is not 'local' or 'test'."""
    if settings.app_env not in ALLOWED_E2E_SEED_ENVS:
        raise RuntimeError(
            f"Refusing to run seed_e2e when APP_ENV={settings.app_env!r}. "
            "seed_e2e is strictly restricted to APP_ENV in {'local', 'test'}."
        )


async def seed_e2e_fixtures(
    session: AsyncSession,
    *,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Fail-closed idempotent E2E fixture seeder."""
    effective_settings = settings or get_settings()
    assert_e2e_seed_allowed(effective_settings)
    summary = await seed_e2e_catalog_fixtures(session, now=now)
    _, ruleset_changed = await seed_dev_clinical_ruleset(session, settings=effective_settings)
    summary["clinical_rulesets_changed"] = int(ruleset_changed)
    admin_changed = await ensure_user_role(
        session,
        clerk_user_id=E2E_CATALOG_ADMIN_CLERK_ID,
        role=Role.CATALOG_ADMINISTRATOR,
        reason="Deterministic E2E Catalog Administrator bootstrap",
    )
    summary["e2e_catalog_admin_changed"] = int(admin_changed)
    reviewer_1_changed = await ensure_user_role(
        session,
        clerk_user_id=E2E_CLINICAL_REVIEWER_1_CLERK_ID,
        role=Role.CLINICAL_REVIEWER,
        reason="Deterministic E2E Clinical Reviewer 1 bootstrap",
    )
    summary["e2e_clinical_reviewer_1_changed"] = int(reviewer_1_changed)
    reviewer_2_changed = await ensure_user_role(
        session,
        clerk_user_id=E2E_CLINICAL_REVIEWER_2_CLERK_ID,
        role=Role.CLINICAL_REVIEWER,
        reason="Deterministic E2E Clinical Reviewer 2 bootstrap",
    )
    summary["e2e_clinical_reviewer_2_changed"] = int(reviewer_2_changed)
    operator_changed = await ensure_user_role(
        session,
        clerk_user_id=E2E_PLATFORM_OPERATOR_CLERK_ID,
        role=Role.PLATFORM_OPERATOR,
        reason="Deterministic E2E Platform Operator bootstrap",
    )
    summary["e2e_platform_operator_changed"] = int(operator_changed)
    sources_created = await seed_v1_data_sources(session, approve_fixture_sources=True)
    summary["ingestion_data_sources_created"] = sources_created
    return summary


async def _main_async() -> None:
    settings = get_settings()
    assert_e2e_seed_allowed(settings)
    session_factory = get_async_sessionmaker()
    try:
        async with session_factory() as session:
            summary = await seed_e2e_fixtures(session, settings=settings)
            print(f"Seeded E2E catalog fixtures: {summary}")
    finally:
        if get_async_engine.cache_info().currsize > 0:
            await get_async_engine().dispose()


def main() -> None:
    asyncio.run(_main_async())


if __name__ == "__main__":
    main()
