from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import create_app
from app.modules.catalog.infrastructure.repository import CatalogRepository
from app.modules.catalog.interface import (
    CatalogEntityType,
    PublicationStatus,
    VerificationStatus,
    list_catalog_revisions,
    seed_canonical_specialties_and_aliases,
)
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.interface import Role
from app.modules.ingestion.interface import seed_v1_data_sources, sweep_stale_crawl_runs
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_sessionmaker


def _make_test_settings() -> Settings:
    return Settings(
        app_env="test",
        auth_mode="test",
        guest_cookie_signing_key="ingestion-integration-test-key",
        internal_api_token="test-internal-reconcile-secret",
    )


async def _truncate_ingestion_and_catalog() -> None:
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await session.execute(
            text(
                "TRUNCATE TABLE ingestion.staged_changes, ingestion.staged_items, "
                "ingestion.crawl_runs, ingestion.data_sources RESTART IDENTITY CASCADE"
            )
        )
        await session.execute(
            text(
                "TRUNCATE TABLE catalog_revisions, doctor_source_links, "
                "published_schedules, doctor_hospitals, doctor_specialties, "
                "doctors, hospitals, specialty_aliases, specialties "
                "RESTART IDENTITY CASCADE"
            )
        )
        await session.commit()


async def _provision_user(clerk_user_id: str, role: Role) -> UUID:
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        repo = IdentityRepository(session)
        user = await repo.get_or_provision_user(clerk_user_id)
        if user.role != role:
            user, _ = await repo.assign_role(
                actor_user_id=None,
                target_user_id=user.id,
                new_role=role,
                reason="Integration test setup",
            )
        return user.id


@pytest.mark.integration
async def test_reconcile_dedup_pdpa_tombstone_unmapped_specialty_and_heartbeat() -> None:
    await _truncate_ingestion_and_catalog()
    session_factory = get_async_sessionmaker()
    admin_id = await _provision_user("clerk_ing_admin_1", Role.CATALOG_ADMINISTRATOR)

    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)
        cat_repo = CatalogRepository(session)

        # Create a hospital for affiliation heartbeat verification
        durdans = await cat_repo.create_hospital(
            name_i18n={"en": "Durdans Hospital"},
            branch_name="Colombo 03",
            address="3 Alfred Place, Colombo 03",
            city="Colombo",
            district="Colombo",
            province="Western",
            latitude=6.906,
            longitude=79.854,
            phone="+94 11 214 0000",
            website_url="https://www.durdans.com",
            default_booking_url="https://www.durdans.com/appointments/",
            actor_user_id=admin_id,
            reason="Test setup",
        )

        # 1. Existing doctor matched by SLMC number (will have a field diff -> staged update)
        slmc_doc = await cat_repo.create_doctor(
            canonical_name="Kamal Perera",
            title="Dr.",
            qualifications_text="MBBS",
            photo_url=None,
            slmc_number="SLMC-10001",
            slmc_register_type=None,
            verification_status=VerificationStatus.UNVERIFIED_SOURCED,
            publication_status=PublicationStatus.ACTIVE,
            specialty_codes=[("cardiology", True)],
            actor_user_id=admin_id,
            reason="Test setup",
        )

        # 2. Existing doctor matched by (source_id, external_source_key) with zero diff -> heartbeat
        heartbeat_doc = await cat_repo.create_doctor(
            canonical_name="Nimali Silva",
            title="Dr.",
            qualifications_text="MBBS, MD",
            photo_url=None,
            slmc_number=None,
            slmc_register_type=None,
            verification_status=VerificationStatus.UNVERIFIED_SOURCED,
            publication_status=PublicationStatus.ACTIVE,
            specialty_codes=[("obstetrics_gynaecology", True)],
            actor_user_id=admin_id,
            reason="Test setup",
        )

        # 3. Existing doctor for pg_trgm fuzzy duplicate detection
        fuzzy_doc = await cat_repo.create_doctor(
            canonical_name="Wickramarachchi Bandula",
            title="Dr.",
            qualifications_text="MBBS, MS",
            photo_url=None,
            slmc_number=None,
            slmc_register_type=None,
            verification_status=VerificationStatus.UNVERIFIED_SOURCED,
            publication_status=PublicationStatus.ACTIVE,
            specialty_codes=[("general_surgery", True)],
            actor_user_id=admin_id,
            reason="Test setup",
        )

        # 4. PDPA opted-out doctor -> must be suppressed, never staged
        opt_out_doc = await cat_repo.create_doctor(
            canonical_name="Suresh Fernando",
            title="Dr.",
            qualifications_text="MBBS",
            photo_url=None,
            slmc_number=None,
            slmc_register_type=None,
            verification_status=VerificationStatus.UNVERIFIED_SOURCED,
            publication_status=PublicationStatus.ACTIVE,
            specialty_codes=[("general_medicine", True)],
            actor_user_id=admin_id,
            reason="Test setup",
        )
        await cat_repo.suppress_doctor_opt_out(
            opt_out_doc.id,
            actor_user_id=admin_id,
            reason="PDPA erasure request",
        )

    # Create DataSource, link heartbeat_doc, and stage 5 raw items
    source_id = uuid4()
    run_id = uuid4()
    old_observed = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)
    new_observed = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)

    async with session_factory() as session:
        cat_repo = CatalogRepository(session)
        await cat_repo.upsert_doctor_source_link(
            source_id=source_id,
            external_source_key="nimali-silva",
            doctor_id=heartbeat_doc.id,
        )
        await cat_repo.upsert_doctor_hospital(
            doctor_id=heartbeat_doc.id,
            hospital_id=durdans.id,
            booking_url="https://www.durdans.com/appointments/",
            consultation_notes=None,
            source_id=source_id,
            source_label="Durdans Hospital",
            source_url="https://www.durdans.com/our-resident-consultants/",
            last_observed_at=old_observed,
            is_active=True,
            actor_user_id=admin_id,
            reason="Test setup",
        )

        await session.execute(
            text(
                """
                INSERT INTO ingestion.data_sources (
                    id, code, name, spider_name, entity_type, base_url,
                    legal_clearance_status, is_enabled, robots_obey, crawl_delay_sec, crawl_mode
                )
                VALUES (
                    :id, 'durdans', 'Durdans Hospital', 'durdans', 'doctor_profile',
                    'https://www.durdans.com/our-resident-consultants/',
                    'approved', true, false, 2.0, 'fixture'
                )
                """
            ),
            {"id": source_id},
        )
        await session.execute(
            text(
                """
                INSERT INTO ingestion.crawl_runs (id, source_id, status, crawl_mode, items_scraped)
                VALUES (:id, :source_id, 'ingested', 'fixture', 5)
                """
            ),
            {"id": run_id, "source_id": source_id},
        )

        raw_items: list[tuple[str, dict[str, Any]]] = [
            # 1. PDPA suppressed
            (
                "suresh-fernando",
                {
                    "entity_type": "doctor_profile",
                    "source_code": "durdans",
                    "external_source_key": "suresh-fernando",
                    "source_url": "https://www.durdans.com/our-resident-consultants/",
                    "canonical_name": "Suresh Fernando",
                    "title": "Dr.",
                    "qualifications_raw": "MBBS",
                    "raw_specialty_labels": ["General Physician"],
                    "hospital_name": "Durdans Hospital",
                    "slmc_number": None,
                },
            ),
            # 2. Zero-diff heartbeat via (source_id, external_source_key)
            (
                "nimali-silva",
                {
                    "entity_type": "doctor_profile",
                    "source_code": "durdans",
                    "external_source_key": "nimali-silva",
                    "source_url": "https://www.durdans.com/our-resident-consultants/",
                    "canonical_name": "Nimali Silva",
                    "title": "Dr.",
                    "qualifications_raw": "MBBS, MD",
                    "raw_specialty_labels": ["VOG"],
                    "hospital_name": "Durdans Hospital",
                    "slmc_number": None,
                },
            ),
            # 3. Exact SLMC match with field diff (qualifications changed)
            (
                "kamal-perera",
                {
                    "entity_type": "doctor_profile",
                    "source_code": "durdans",
                    "external_source_key": "kamal-perera",
                    "source_url": "https://www.durdans.com/our-resident-consultants/",
                    "canonical_name": "Kamal Perera",
                    "title": "Dr.",
                    "qualifications_raw": "MBBS, MD, FRCP",
                    "raw_specialty_labels": ["Cardiologist"],
                    "hospital_name": "Durdans Hospital",
                    "slmc_number": "SLMC-10001",
                },
            ),
            # 4. pg_trgm fuzzy duplicate candidate
            (
                "wickramarachchi-b",
                {
                    "entity_type": "doctor_profile",
                    "source_code": "durdans",
                    "external_source_key": "wickramarachchi-b",
                    "source_url": "https://www.durdans.com/our-resident-consultants/",
                    "canonical_name": "Wickramarachchi Bandula K",
                    "title": "Dr.",
                    "qualifications_raw": "MBBS, MS",
                    "raw_specialty_labels": ["General Surgeon"],
                    "hospital_name": "Durdans Hospital",
                    "slmc_number": None,
                },
            ),
            # 5. Brand-new doctor with an unmapped specialty label
            (
                "ruwan-jayasinghe",
                {
                    "entity_type": "doctor_profile",
                    "source_code": "durdans",
                    "external_source_key": "ruwan-jayasinghe",
                    "source_url": "https://www.durdans.com/our-resident-consultants/",
                    "canonical_name": "Ruwan Jayasinghe",
                    "title": "Dr.",
                    "qualifications_raw": "MBBS, MD",
                    "raw_specialty_labels": [
                        "Cardiologist",
                        "Interventional Electrophysiology Unit",
                    ],
                    "hospital_name": "Durdans Hospital",
                    "slmc_number": None,
                },
            ),
        ]

        import json

        for idx, (ext_key, payload) in enumerate(raw_items):
            await session.execute(
                text(
                    """
                    INSERT INTO ingestion.staged_items (
                        id, crawl_run_id, source_id, entity_type, external_source_key,
                        source_url, raw_hash, payload, ingest_status, scraped_at
                    )
                    VALUES (
                        :id, :run_id, :source_id, 'doctor_profile', :ext_key,
                        :url, :raw_hash, CAST(:payload AS jsonb), 'raw_ingested', :scraped_at
                    )
                    """
                ),
                {
                    "id": uuid4(),
                    "run_id": run_id,
                    "source_id": source_id,
                    "ext_key": ext_key,
                    "url": payload["source_url"],
                    "raw_hash": f"{idx:064d}",
                    "payload": json.dumps(payload),
                    "scraped_at": new_observed,
                },
            )
        await session.commit()

    settings = _make_test_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Missing/wrong token -> 401
        unauth = await client.post(f"/internal/ingestion/crawl-runs/{run_id}/reconcile")
        assert unauth.status_code == 401

        wrong = await client.post(
            f"/internal/ingestion/crawl-runs/{run_id}/reconcile",
            headers={"X-Internal-Token": "wrong-secret"},
        )
        assert wrong.status_code == 401

        # Authenticated reconcile
        resp = await client.post(
            f"/internal/ingestion/crawl-runs/{run_id}/reconcile",
            headers={"X-Internal-Token": settings.internal_api_token},
        )
        assert resp.status_code == 200, resp.text
        summary = resp.json()
        assert summary["status"] == "completed"
        assert summary["itemsSuppressedOptOut"] == 1
        assert summary["itemsUnchangedHeartbeat"] == 1
        assert summary["stagedChangesCreated"] == 3

        # Verify heartbeat updated last_observed_at on doctor_hospitals
        async with session_factory() as session:
            refreshed = await CatalogRepository(session).get_doctor_by_id(
                heartbeat_doc.id, include_inactive=True
            )
            assert refreshed is not None
            assert refreshed.affiliations[0].last_observed_at >= new_observed

        # Inspect staged changes as Catalog Administrator
        admin_headers = {"X-Test-Clerk-User-Id": "clerk_ing_admin_1"}
        list_resp = await client.get(
            f"/api/ingestion/admin/staged-changes?crawl_run_id={run_id}",
            headers=admin_headers,
        )
        assert list_resp.status_code == 200
        changes = {c["externalSourceKey"]: c for c in list_resp.json()}
        assert set(changes.keys()) == {"kamal-perera", "wickramarachchi-b", "ruwan-jayasinghe"}

        # SLMC match diff
        assert changes["kamal-perera"]["changeType"] == "update"
        assert changes["kamal-perera"]["matchMethod"] == "slmc_number"
        assert changes["kamal-perera"]["matchedEntityId"] == str(slmc_doc.id)
        assert "qualifications_text" in changes["kamal-perera"]["diffFields"]

        # pg_trgm duplicate candidate
        assert changes["wickramarachchi-b"]["changeType"] == "duplicate_candidate"
        assert changes["wickramarachchi-b"]["matchMethod"] == "pg_trgm"
        assert str(fuzzy_doc.id) in changes["wickramarachchi-b"]["duplicateCandidateIds"]

        # Unmapped specialty label flagged (not dropped or coerced to general_medicine)
        assert changes["ruwan-jayasinghe"]["changeType"] == "new"
        assert changes["ruwan-jayasinghe"]["resolvedSpecialtyCodes"] == ["cardiology"]
        assert changes["ruwan-jayasinghe"]["unmappedSpecialtyLabels"] == [
            "Interventional Electrophysiology Unit"
        ]

        # Approve new doctor with one-click alias mapping -> creates doctor + catalog_revisions
        approve_resp = await client.post(
            f"/api/ingestion/admin/staged-changes/{changes['ruwan-jayasinghe']['id']}/approve",
            headers=admin_headers,
            json={
                "reason": "Verified from Durdans resident directory",
                "newSpecialtyAliases": [
                    {
                        "alias": "Interventional Electrophysiology Unit",
                        "specialtyCode": "cardiology",
                    }
                ],
            },
        )
        assert approve_resp.status_code == 200, approve_resp.text
        approved_data = approve_resp.json()
        assert approved_data["reviewStatus"] == "approved"
        created_doctor_id = UUID(approved_data["appliedEntityId"])

        # Merge duplicate candidate into fuzzy_doc -> records MERGE revision
        merge_resp = await client.post(
            f"/api/ingestion/admin/staged-changes/{changes['wickramarachchi-b']['id']}/merge",
            headers=admin_headers,
            json={
                "targetDoctorId": str(fuzzy_doc.id),
                "reason": "Confirmed same consultant",
            },
        )
        assert merge_resp.status_code == 200, merge_resp.text
        assert merge_resp.json()["reviewStatus"] == "merged"

        # Reject SLMC update -> no catalog mutation
        reject_resp = await client.post(
            f"/api/ingestion/admin/staged-changes/{changes['kamal-perera']['id']}/reject",
            headers=admin_headers,
            json={"reason": "Outdated qualification string"},
        )
        assert reject_resp.status_code == 200, reject_resp.text
        assert reject_resp.json()["reviewStatus"] == "rejected"

    # Verify catalog_revisions recorded for approve & merge
    async with session_factory() as session:
        created_revs = await list_catalog_revisions(
            session, entity_type=CatalogEntityType.DOCTOR, entity_id=created_doctor_id
        )
        assert any(r.action.value == "create" for r in created_revs)

        merged_revs = await list_catalog_revisions(
            session, entity_type=CatalogEntityType.DOCTOR, entity_id=fuzzy_doc.id
        )
        assert any(r.action.value == "merge" for r in merged_revs)


@pytest.mark.integration
async def test_admin_rbac_legal_clearance_gate_and_lifespan_crash_sweep() -> None:
    await _truncate_ingestion_and_catalog()
    await _provision_user("clerk_ing_admin_2", Role.CATALOG_ADMINISTRATOR)
    await _provision_user("clerk_ing_patient_1", Role.PATIENT)

    settings = _make_test_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Patient cannot access admin ingestion endpoints
        patient_resp = await client.get(
            "/api/ingestion/admin/data-sources",
            headers={"X-Test-Clerk-User-Id": "clerk_ing_patient_1"},
        )
        assert patient_resp.status_code == 403

        admin_headers = {"X-Test-Clerk-User-Id": "clerk_ing_admin_2"}
        # Create pending_review DataSource
        create_resp = await client.post(
            "/api/ingestion/admin/data-sources",
            headers=admin_headers,
            json={
                "code": "nawaloka",
                "name": "Nawaloka Hospital",
                "spiderName": "nawaloka",
                "entityType": "hospital_branch",
                "baseUrl": "https://www.nawaloka.com/",
                "legalClearanceStatus": "pending_review",
                "isEnabled": True,
                "robotsObey": False,
                "crawlDelaySec": 2.0,
                "crawlMode": "fixture",
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        source_id = create_resp.json()["id"]

        # Triggering crawl run on unapproved source is rejected
        blocked_resp = await client.post(
            f"/api/ingestion/admin/data-sources/{source_id}/crawl-runs",
            headers=admin_headers,
            json={},
        )
        assert blocked_resp.status_code == 400

    # Test lifespan crash sweep marks stale 'running' runs as 'failed' and keeps fresh ones
    session_factory = get_async_sessionmaker()
    stale_run_id = uuid4()
    fresh_run_id = uuid4()
    now = datetime.now(UTC)

    async with session_factory() as session:
        await session.execute(
            text(
                """
                INSERT INTO ingestion.crawl_runs (
                    id, source_id, status, crawl_mode, started_at, updated_at
                )
                VALUES
                    (:stale_id, :source_id, 'running', 'fixture', :stale_ts, :stale_ts),
                    (:fresh_id, :source_id, 'running', 'fixture', :fresh_ts, :fresh_ts)
                """
            ),
            {
                "stale_id": stale_run_id,
                "fresh_id": fresh_run_id,
                "source_id": UUID(source_id),
                "stale_ts": now - timedelta(hours=2),
                "fresh_ts": now - timedelta(minutes=2),
            },
        )
        await session.commit()

    swept_count = await sweep_stale_crawl_runs(
        session_factory,
        stale_after_seconds=1800,
        now=now,
    )
    assert swept_count == 1

    async with session_factory() as session:
        rows = (
            await session.execute(
                text("SELECT id, status FROM ingestion.crawl_runs WHERE id IN (:a, :b)"),
                {"a": stale_run_id, "b": fresh_run_id},
            )
        ).all()
        statuses = {row[0]: row[1] for row in rows}
        assert statuses[stale_run_id] == "failed"
        assert statuses[fresh_run_id] == "running"


@pytest.mark.integration
async def test_seed_v1_data_sources_seeds_four_sources_with_nawaloka_pending_review() -> None:
    await _truncate_ingestion_and_catalog()
    session_factory = get_async_sessionmaker()

    async with session_factory() as session:
        created = await seed_v1_data_sources(session, approve_fixture_sources=True)
        assert created == 4

        # Idempotent on repeat invocation
        created_again = await seed_v1_data_sources(session, approve_fixture_sources=True)
        assert created_again == 0

        rows = (
            await session.execute(
                text(
                    "SELECT code, spider_name, entity_type, legal_clearance_status, "
                    "is_enabled, crawl_mode FROM ingestion.data_sources ORDER BY code"
                )
            )
        ).all()

    by_code = {row[0]: row for row in rows}
    assert set(by_code.keys()) == {"asiri", "durdans", "nawaloka", "ninewells"}

    assert by_code["durdans"][3] == "approved"
    assert by_code["durdans"][4] is True
    assert by_code["ninewells"][3] == "approved"
    assert by_code["ninewells"][4] is True
    assert by_code["asiri"][3] == "approved"
    assert by_code["asiri"][4] is True

    # Nawaloka MUST remain pending_review and disabled by default
    assert by_code["nawaloka"][3] == "pending_review"
    assert by_code["nawaloka"][4] is False


@pytest.mark.integration
async def test_fixture_mode_crawl_run_end_to_end_populates_staged_changes() -> None:
    """Run real Ninewells Scrapy spider in fixture mode as crawler_writer and reconcile."""
    import os
    import subprocess
    from pathlib import Path

    await _truncate_ingestion_and_catalog()
    session_factory = get_async_sessionmaker()

    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)
        await seed_v1_data_sources(session, approve_fixture_sources=True)
        source_id = (
            await session.execute(
                text("SELECT id FROM ingestion.data_sources WHERE code = 'ninewells'")
            )
        ).scalar_one()
        run_id = uuid4()
        await session.execute(
            text(
                "INSERT INTO ingestion.crawl_runs (id, source_id, status, crawl_mode) "
                "VALUES (:r, :s, 'running', 'fixture')"
            ),
            {"r": run_id, "s": source_id},
        )
        await session.commit()

    crawler_dir = Path(__file__).resolve().parents[3] / "crawler"
    scrapy_bin = (
        crawler_dir / ".venv" / "Scripts" / "scrapy.exe"
        if os.name == "nt"
        else crawler_dir / ".venv" / "bin" / "scrapy"
    )
    assert scrapy_bin.is_file(), f"Expected crawler virtualenv scrapy binary at {scrapy_bin}"

    base_url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    scheme, rest = base_url.split("://", 1)
    _, host_and_db = rest.split("@", 1)
    crawler_db_url = f"{scheme}://crawler_writer:crawler_password@{host_and_db}"

    env = {
        **os.environ,
        "APP_ENV": "test",
        "CRAWLER_DATABASE_URL": crawler_db_url,
    }
    completed = subprocess.run(
        [
            str(scrapy_bin),
            "crawl",
            "ninewells",
            "-a",
            f"crawl_run_id={run_id}",
            "-a",
            f"source_id={source_id}",
            "-a",
            "source_code=ninewells",
            "-a",
            "crawl_mode=fixture",
            "--loglevel=WARNING",
        ],
        cwd=crawler_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, f"Scrapy failed: {completed.stderr}"

    # Trigger Phase-2 reconcile via internal API endpoint
    test_settings = _make_test_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reconcile_resp = await client.post(
            f"/internal/ingestion/crawl-runs/{run_id}/reconcile",
            headers={"X-Internal-Token": test_settings.internal_api_token},
        )
        assert reconcile_resp.status_code == 200, reconcile_resp.text
        rec_body = reconcile_resp.json()
        assert rec_body["status"] == "completed"
        assert rec_body["stagedChangesCreated"] == 8
        assert rec_body["unmappedSpecialtyCount"] == 0

    async with session_factory() as session:
        run_row = (
            await session.execute(
                text(
                    "SELECT status, items_scraped, items_skipped_non_doctor "
                    "FROM ingestion.crawl_runs WHERE id = :r"
                ),
                {"r": run_id},
            )
        ).one()
        assert run_row == ("completed", 8, 7)

        pending_count = (
            await session.execute(
                text(
                    "SELECT count(*) FROM ingestion.staged_changes "
                    "WHERE crawl_run_id = :r AND review_status = 'pending'"
                ),
                {"r": run_id},
            )
        ).scalar_one()
        assert pending_count == 8
