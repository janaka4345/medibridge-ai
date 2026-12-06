from datetime import UTC, datetime, time, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.cli.seed_e2e import (
    DOCTOR_DILSHAN_ID,
    DOCTOR_KASUN_ID,
    DOCTOR_NIMALI_ID,
    DOCTOR_RUWAN_ID,
    assert_e2e_seed_allowed,
    seed_e2e_fixtures,
)
from app.main import create_app
from app.modules.catalog.interface import (
    DoctorSearchFilters,
    ScheduleFreshness,
    VerificationStatus,
    get_doctors_by_ids,
    resolve_specialty_codes,
    search_doctors,
    seed_canonical_specialties_and_aliases,
)
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.interface import Role
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_sessionmaker


def _make_test_settings() -> Settings:
    return Settings(
        app_env="test",
        auth_mode="test",
        guest_cookie_signing_key="catalog-integration-test-signing-key",
    )


async def _truncate_catalog_tables() -> None:
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await session.execute(
            text(
                "TRUNCATE TABLE catalog_revisions, doctor_source_links, "
                "published_schedules, doctor_hospitals, doctor_specialties, "
                "doctors, hospitals, specialty_aliases, specialties "
                "RESTART IDENTITY CASCADE"
            )
        )
        await session.commit()


async def _provision_user_with_role(clerk_user_id: str, role: Role) -> UUID:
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
async def test_seed_canonical_specialties_and_resolve_aliases() -> None:
    await _truncate_catalog_tables()
    session_factory = get_async_sessionmaker()

    async with session_factory() as session:
        created_1, aliases_1 = await seed_canonical_specialties_and_aliases(session)
        assert created_1 == 19
        assert aliases_1 >= 20

        # Idempotent second run creates zero duplicates
        created_2, aliases_2 = await seed_canonical_specialties_and_aliases(session)
        assert created_2 == 0
        assert aliases_2 == 0

        resolved = await resolve_specialty_codes(
            session, ["cardiology", "VOG", "VP", "ENT Surgeon", "unknown_xyz"]
        )
        assert resolved["cardiology"].code == "cardiology"
        assert resolved["VOG"].code == "obstetrics_gynaecology"
        assert resolved["VP"].code == "general_medicine"
        assert resolved["ENT Surgeon"].code == "ent"
        assert "unknown_xyz" not in resolved


@pytest.mark.integration
async def test_seed_e2e_fail_closed_and_deterministic_ranking_freshness_postgis() -> None:
    # Fail-closed guard refuses non-local/test environments
    for forbidden_env in ("dev", "staging", "production"):
        with pytest.raises(RuntimeError, match="Refusing to run seed_e2e"):
            assert_e2e_seed_allowed(Settings(app_env=forbidden_env))  # type: ignore[arg-type]

    await _truncate_catalog_tables()
    session_factory = get_async_sessionmaker()
    fixed_now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)

    async with session_factory() as session:
        summary = await seed_e2e_fixtures(session, settings=_make_test_settings(), now=fixed_now)
        assert summary["hospitals"] == 4
        assert summary["doctors"] == 5

        # Idempotent re-run
        summary2 = await seed_e2e_fixtures(session, settings=_make_test_settings(), now=fixed_now)
        assert summary2["specialties_created"] == 0

        # 1. Cardiology search: Verified Specialist > Verified General > Unverified Sourced
        cardio_res = await search_doctors(
            session,
            DoctorSearchFilters(specialty_codes=("cardiology",)),
            now=fixed_now,
        )
        assert [hit.doctor.id for hit in cardio_res.items] == [
            DOCTOR_RUWAN_ID,
            DOCTOR_NIMALI_ID,
            DOCTOR_KASUN_ID,
        ]
        assert (
            cardio_res.items[0].doctor.effective_verification_status
            == VerificationStatus.SPECIALIST_VERIFIED
        )
        assert (
            cardio_res.items[1].doctor.effective_verification_status
            == VerificationStatus.GENERAL_VERIFIED
        )
        assert (
            cardio_res.items[2].doctor.effective_verification_status
            == VerificationStatus.UNVERIFIED_SOURCED
        )
        assert (
            cardio_res.items[2].doctor.verification_badge_label
            == "Unverified — sourced from Ninewells Hospital"
        )

        # 2. Freshness 30d stale badge vs 90d auto-hide schedule
        # Kasun has a 45-day-old schedule -> STALE ("May be outdated")
        kasun_scheds = cardio_res.items[2].doctor.affiliations[0].schedules
        assert len(kasun_scheds) == 1
        assert kasun_scheds[0].freshness == ScheduleFreshness.STALE
        assert kasun_scheds[0].freshness_label == "May be outdated"

        # Dilshan has a 120-day-old schedule -> auto-hidden, affiliation stays visible
        obg_res = await search_doctors(
            session,
            DoctorSearchFilters(specialty_codes=("VOG",)),
            now=fixed_now,
        )
        assert [hit.doctor.id for hit in obg_res.items] == [DOCTOR_DILSHAN_ID]
        dilshan_aff = obg_res.items[0].doctor.affiliations[0]
        assert dilshan_aff.schedules == ()
        assert dilshan_aff.schedule_notice == "Check hospital for current schedule"

        # Filtering by Dilshan's expired schedule dayOfWeek=4 excludes Dilshan
        obg_day_res = await search_doctors(
            session,
            DoctorSearchFilters(specialty_codes=("obstetrics_gynaecology",), day_of_week=4),
            now=fixed_now,
        )
        assert obg_day_res.total == 0

        # 3. PostGIS proximity & distance ranking within the same verification tier
        # Near Durdans (6.9022, 79.8529): Ruwan (~0km) ranks before Dilshan (~3km)
        colombo_geo = await search_doctors(
            session,
            DoctorSearchFilters(latitude=6.9022, longitude=79.8529, radius_km=15.0),
            now=fixed_now,
        )
        colombo_ids = [hit.doctor.id for hit in colombo_geo.items]
        assert colombo_geo.total == 4
        assert colombo_geo.applied_radius_km == 15.0
        assert colombo_geo.used_district_fallback is False
        assert colombo_ids.index(DOCTOR_RUWAN_ID) < colombo_ids.index(DOCTOR_DILSHAN_ID)

        # Near Ninewells (6.8891, 79.8768): Dilshan (~0km) ranks before Ruwan (~3km)
        ninewells_geo = await search_doctors(
            session,
            DoctorSearchFilters(latitude=6.8891, longitude=79.8768, radius_km=15.0),
            now=fixed_now,
        )
        ninewells_ids = [hit.doctor.id for hit in ninewells_geo.items]
        assert ninewells_ids.index(DOCTOR_DILSHAN_ID) < ninewells_ids.index(DOCTOR_RUWAN_ID)

        # 4. District fallback when coordinates are far from hospitals + direct city filter
        fallback_res = await search_doctors(
            session,
            DoctorSearchFilters(
                latitude=6.0535,  # Galle (~115km away)
                longitude=80.2210,
                radius_km=15.0,
                district="Kandy",
            ),
            now=fixed_now,
        )
        assert fallback_res.used_district_fallback is True
        assert fallback_res.total == 1
        assert fallback_res.items[0].doctor.affiliations[0].hospital.district == "Kandy"

        city_res = await search_doctors(
            session,
            DoctorSearchFilters(city="Kandy"),
            now=fixed_now,
        )
        assert city_res.total == 1
        assert city_res.items[0].doctor.affiliations[0].hospital.city == "Kandy"

        # 5. verified_only excludes unverified_sourced
        verified_cardio = await search_doctors(
            session,
            DoctorSearchFilters(specialty_codes=("cardiology",), verified_only=True),
            now=fixed_now,
        )
        assert [hit.doctor.id for hit in verified_cardio.items] == [
            DOCTOR_RUWAN_ID,
            DOCTOR_NIMALI_ID,
        ]

        # 6. get_doctors_by_ids preserves order
        hydrated = await get_doctors_by_ids(
            session, [DOCTOR_KASUN_ID, DOCTOR_RUWAN_ID], now=fixed_now
        )
        assert [d.id for d in hydrated] == [DOCTOR_KASUN_ID, DOCTOR_RUWAN_ID]


@pytest.mark.integration
async def test_catalog_admin_crud_rbac_and_pdpa_suppression_via_http() -> None:
    await _truncate_catalog_tables()
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)

    admin_clerk_id = f"user_cat_admin_{uuid4().hex[:8]}"
    patient_clerk_id = f"user_patient_{uuid4().hex[:8]}"
    await _provision_user_with_role(admin_clerk_id, Role.CATALOG_ADMINISTRATOR)
    await _provision_user_with_role(patient_clerk_id, Role.PATIENT)

    settings = _make_test_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    admin_headers = {"X-Test-Clerk-User-Id": admin_clerk_id}
    patient_headers = {"X-Test-Clerk-User-Id": patient_clerk_id}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Public specialties endpoint returns 19 canonical specialties
        specs_resp = await client.get("/api/catalog/specialties")
        assert specs_resp.status_code == 200
        assert len(specs_resp.json()) == 19

        # Patient is forbidden from admin endpoints
        forbidden = await client.post(
            "/api/catalog/admin/hospitals",
            headers=patient_headers,
            json={"nameI18n": {"en": "Unauthorized Hospital"}},
        )
        assert forbidden.status_code == 403

        # Catalog Admin creates hospital with PostGIS coordinates
        hosp_resp = await client.post(
            "/api/catalog/admin/hospitals",
            headers=admin_headers,
            json={
                "nameI18n": {"en": "Lanka Hospitals", "si": None, "ta": None},
                "city": "Colombo",
                "district": "Colombo",
                "province": "Western",
                "latitude": 6.8935,
                "longitude": 79.8781,
                "defaultBookingUrl": "https://www.lankahospitals.com/channeling",
                "reason": "Add Lanka Hospitals",
            },
        )
        assert hosp_resp.status_code == 201
        hosp_id = hosp_resp.json()["id"]
        assert abs(hosp_resp.json()["latitude"] - 6.8935) < 0.001

        # Catalog Admin can extend canonical specialties
        new_spec = await client.post(
            "/api/catalog/admin/specialties",
            headers=admin_headers,
            json={
                "code": "sports_medicine",
                "nameI18n": {"en": "Sports Medicine", "si": None, "ta": None},
                "reason": "Extend canonical specialties",
            },
        )
        assert new_spec.status_code == 201
        assert new_spec.json()["code"] == "sports_medicine"

        # Creating a doctor directly as verified without /verify is rejected
        bad_verify_create = await client.post(
            "/api/catalog/admin/doctors",
            headers=admin_headers,
            json={
                "canonicalName": "Dr. Bypass Attempt",
                "verificationStatus": "specialist_verified",
                "reason": "Should fail invariant",
            },
        )
        assert bad_verify_create.status_code == 400

        # Catalog Admin creates doctor
        doc_resp = await client.post(
            "/api/catalog/admin/doctors",
            headers=admin_headers,
            json={
                "canonicalName": "Dr. Saman Kumara",
                "title": "Consultant Dermatologist",
                "specialties": [{"code": "dermatology", "isPrimary": True}],
                "reason": "Create dermatologist profile",
            },
        )
        assert doc_resp.status_code == 201
        doc_id = doc_resp.json()["id"]
        assert doc_resp.json()["verificationStatus"] == "unverified_sourced"

        # Verify doctor
        verify_resp = await client.post(
            f"/api/catalog/admin/doctors/{doc_id}/verify",
            headers=admin_headers,
            json={
                "slmcNumber": "SLMC-DERM-777",
                "slmcRegisterType": "specialist",
                "verificationMethod": "manual_slmc_lookup",
                "reason": "Verified on SLMC registry",
            },
        )
        assert verify_resp.status_code == 200
        assert verify_resp.json()["verificationStatus"] == "specialist_verified"

        # Add affiliation and fresh schedule
        aff_resp = await client.post(
            f"/api/catalog/admin/doctors/{doc_id}/affiliations",
            headers=admin_headers,
            json={
                "hospitalId": hosp_id,
                "sourceLabel": "Lanka Hospitals",
                "reason": "Link hospital affiliation",
            },
        )
        assert aff_resp.status_code == 201
        aff_id = aff_resp.json()["id"]

        sched_resp = await client.post(
            f"/api/catalog/admin/affiliations/{aff_id}/schedules",
            headers=admin_headers,
            json={
                "dayOfWeek": 2,
                "startTime": time(17, 0).isoformat(),
                "endTime": time(19, 0).isoformat(),
                "feeMinLkr": 3000,
                "lastObservedAt": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                "reason": "Add Wednesday clinic",
            },
        )
        assert sched_resp.status_code == 201
        assert sched_resp.json()["freshness"] == "fresh"

        # Public search finds the doctor
        search_resp = await client.get(
            "/api/catalog/doctors",
            params={"specialty": "dermatology", "district": "Colombo"},
        )
        assert search_resp.status_code == 200
        assert search_resp.json()["total"] == 1
        assert search_resp.json()["items"][0]["doctor"]["id"] == doc_id

        # Direct PATCH to suppressed_opt_out without using PDPA workflow is rejected
        bad_suppress_patch = await client.patch(
            f"/api/catalog/admin/doctors/{doc_id}",
            headers=admin_headers,
            json={
                "publicationStatus": "suppressed_opt_out",
                "reason": "Should fail PDPA invariant",
            },
        )
        assert bad_suppress_patch.status_code == 400

        # PDPA opt-out suppression hides doctor from search & detail and prevents resurrection
        suppress_resp = await client.post(
            f"/api/catalog/admin/doctors/{doc_id}/suppress-opt-out",
            headers=admin_headers,
            json={"reason": "Doctor requested PDPA opt-out erasure"},
        )
        assert suppress_resp.status_code == 200
        assert suppress_resp.json()["publicationStatus"] == "suppressed_opt_out"

        detail_after = await client.get(f"/api/catalog/doctors/{doc_id}")
        assert detail_after.status_code == 404

        search_after = await client.get(
            "/api/catalog/doctors",
            params={"specialty": "dermatology", "district": "Colombo"},
        )
        assert search_after.status_code == 200
        assert search_after.json()["total"] == 0

        # Tombstone blocks resurrection even when slmcNumber is omitted (e.g. hospital crawl)
        resurrect = await client.post(
            "/api/catalog/admin/doctors",
            headers=admin_headers,
            json={
                "canonicalName": "Dr. Saman Kumara",
                "specialties": [{"code": "dermatology", "isPrimary": True}],
                "reason": "Attempted re-add without SLMC after opt-out",
            },
        )
        assert resurrect.status_code == 400

        # Append-only catalog revisions recorded all mutations
        rev_resp = await client.get(
            "/api/catalog/admin/revisions",
            headers=admin_headers,
            params={"entityType": "doctor", "entityId": doc_id},
        )
        assert rev_resp.status_code == 200
        actions = {r["action"] for r in rev_resp.json()}
        assert {"create", "verify", "suppress_opt_out"}.issubset(actions)

        # Admin list endpoints return suppressed doctors, hospitals, and specialty aliases
        admin_docs_resp = await client.get(
            "/api/catalog/admin/doctors",
            headers=admin_headers,
            params={"publicationStatus": "suppressed_opt_out"},
        )
        assert admin_docs_resp.status_code == 200
        assert any(d["id"] == doc_id for d in admin_docs_resp.json())

        admin_hosps_resp = await client.get(
            "/api/catalog/admin/hospitals",
            headers=admin_headers,
        )
        assert admin_hosps_resp.status_code == 200
        assert any(h["id"] == hosp_id for h in admin_hosps_resp.json())

        admin_aliases_resp = await client.get(
            "/api/catalog/admin/specialty-aliases",
            headers=admin_headers,
            params={"specialtyCode": "cardiology"},
        )
        assert admin_aliases_resp.status_code == 200
        assert any(a["specialtyCode"] == "cardiology" for a in admin_aliases_resp.json())

        # Non-admin receives 403 on admin list endpoints
        patient_docs_resp = await client.get(
            "/api/catalog/admin/doctors",
            headers=patient_headers,
        )
        assert patient_docs_resp.status_code == 403
