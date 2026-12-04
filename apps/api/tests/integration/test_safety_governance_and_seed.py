"""Integration tests for Clinical Ruleset governance, fail-closed draft mode, and seeding."""

from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import create_app
from app.modules.catalog.interface import seed_canonical_specialties_and_aliases
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.interface import Role
from app.modules.safety.interface import (
    DraftModeNotAllowedError,
    RulesetStatus,
    RulesetValidationError,
    get_active_clinical_ruleset,
    load_dev_seed_ruleset_payload,
    seed_dev_clinical_ruleset,
    validate_safety_startup_config,
)
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_sessionmaker


def _make_test_settings(*, dev_allow_draft: bool = False) -> Settings:
    return Settings(
        app_env="test",
        auth_mode="test",
        dev_allow_draft=dev_allow_draft,
        guest_cookie_signing_key="safety-integration-test-signing-key",
    )


async def _truncate_safety_and_catalog_tables() -> None:
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await session.execute(
            text(
                "TRUNCATE TABLE clinical_ruleset_audit_logs, clinical_rulesets, "
                "catalog_revisions, doctor_source_links, published_schedules, "
                "doctor_hospitals, doctor_specialties, doctors, hospitals, "
                "specialty_aliases, specialties "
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
                reason="Safety integration test setup",
            )
        return user.id


@pytest.mark.integration
async def test_seed_clinical_ruleset_is_idempotent_resolves_specialties_and_respects_active() -> (
    None
):
    await _truncate_safety_and_catalog_tables()
    session_factory = get_async_sessionmaker()

    # Fails fast when canonical specialties are not yet seeded
    async with session_factory() as session:
        with pytest.raises(RulesetValidationError, match="Unknown or unseeded"):
            await seed_dev_clinical_ruleset(
                session,
                settings=_make_test_settings(dev_allow_draft=True),
            )

    # Seed canonical specialties first
    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)

    # First seed auto-activates v0.1.0-dev draft when dev_allow_draft=True
    async with session_factory() as session:
        rec1, changed1 = await seed_dev_clinical_ruleset(
            session,
            settings=_make_test_settings(dev_allow_draft=True),
        )
        assert changed1 is True
        assert rec1.version == "0.1.0-dev"
        assert rec1.status == RulesetStatus.DRAFT
        assert rec1.is_active is True
        # Every mapping resolved specialty_code -> specialty_id UUID
        assert all(m.specialty_id is not None for m in rec1.payload.symptom_specialty_mappings)

    # Second run is a pure idempotent no-op
    async with session_factory() as session:
        rec2, changed2 = await seed_dev_clinical_ruleset(
            session,
            settings=_make_test_settings(dev_allow_draft=True),
        )
        assert changed2 is False
        assert rec2.id == rec1.id

    # Draft ruleset is hidden when dev_allow_draft=False (fail-closed)
    async with session_factory() as session:
        active_when_disabled = await get_active_clinical_ruleset(
            session,
            settings=_make_test_settings(dev_allow_draft=False),
        )
        assert active_when_disabled is None

        active_when_enabled = await get_active_clinical_ruleset(
            session,
            settings=_make_test_settings(dev_allow_draft=True),
        )
        assert active_when_enabled is not None
        assert active_when_enabled.id == rec1.id


@pytest.mark.integration
async def test_dev_allow_draft_fails_closed_outside_local_dev_test() -> None:
    for forbidden_env in ("staging", "production"):
        with pytest.raises(DraftModeNotAllowedError):
            validate_safety_startup_config(
                Settings(app_env=forbidden_env, dev_allow_draft=True)  # type: ignore[arg-type]
            )

    # Allowed in local/dev/test
    for allowed_env in ("local", "dev", "test"):
        validate_safety_startup_config(
            Settings(app_env=allowed_env, dev_allow_draft=True)  # type: ignore[arg-type]
        )


@pytest.mark.integration
async def test_clinical_ruleset_governance_lifecycle_rbac_and_no_overwrite() -> None:
    await _truncate_safety_and_catalog_tables()
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)

    reviewer_a_clerk = "clerk_reviewer_a"
    reviewer_b_clerk = "clerk_reviewer_b"
    catalog_admin_clerk = "clerk_catalog_admin_safety"
    patient_clerk = "clerk_patient_safety"

    reviewer_a_id = await _provision_user_with_role(reviewer_a_clerk, Role.CLINICAL_REVIEWER)
    reviewer_b_id = await _provision_user_with_role(reviewer_b_clerk, Role.CLINICAL_REVIEWER)
    await _provision_user_with_role(catalog_admin_clerk, Role.CATALOG_ADMINISTRATOR)
    await _provision_user_with_role(patient_clerk, Role.PATIENT)

    test_settings = _make_test_settings(dev_allow_draft=False)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings

    seed_payload = load_dev_seed_ruleset_payload().model_copy(update={"version": "1.0.0"})
    payload_dict = seed_payload.model_dump(mode="json", by_alias=True)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # RBAC: catalog_admin and patient are forbidden from Clinical Reviewer endpoints
        for non_reviewer in (catalog_admin_clerk, patient_clerk):
            denied = await client.get(
                "/api/safety/rulesets",
                headers={"X-Test-Clerk-User-Id": non_reviewer},
            )
            assert denied.status_code == 403

        # 1. Create draft as Reviewer A
        create_res = await client.post(
            "/api/safety/rulesets",
            headers={"X-Test-Clerk-User-Id": reviewer_a_clerk},
            json={"payload": payload_dict, "changeSummary": "Initial clinically reviewed v1.0.0"},
        )
        assert create_res.status_code == 201
        created = create_res.json()
        ruleset_id = created["id"]
        assert created["version"] == "1.0.0"
        assert created["status"] == "draft"
        assert created["isActive"] is False
        assert created["createdBy"] == str(reviewer_a_id)

        # Duplicate version rejected with 409
        dup_res = await client.post(
            "/api/safety/rulesets",
            headers={"X-Test-Clerk-User-Id": reviewer_a_clerk},
            json={"payload": payload_dict},
        )
        assert dup_res.status_code == 409

        # Cannot activate directly from draft (400)
        bad_activate = await client.post(
            f"/api/safety/rulesets/{ruleset_id}/activate",
            headers={"X-Test-Clerk-User-Id": reviewer_b_clerk},
        )
        assert bad_activate.status_code == 400

        # 2. Submit for review (draft -> in_review)
        submit_res = await client.post(
            f"/api/safety/rulesets/{ruleset_id}/submit",
            headers={"X-Test-Clerk-User-Id": reviewer_a_clerk},
            json={"reason": "Ready for peer clinical review"},
        )
        assert submit_res.status_code == 200
        assert submit_res.json()["status"] == "in_review"

        # 3. Self-approval MUST fail with 403 (approved_by != created_by)
        self_approve_res = await client.post(
            f"/api/safety/rulesets/{ruleset_id}/approve",
            headers={"X-Test-Clerk-User-Id": reviewer_a_clerk},
            json={"reason": "Attempting self-approval"},
        )
        assert self_approve_res.status_code == 403

        # 4. Distinct Clinical Reviewer B approves (in_review -> approved)
        approve_res = await client.post(
            f"/api/safety/rulesets/{ruleset_id}/approve",
            headers={"X-Test-Clerk-User-Id": reviewer_b_clerk},
            json={"reason": "Verified all 10 emergency & 6 urgent rules"},
        )
        assert approve_res.status_code == 200
        approved = approve_res.json()
        assert approved["status"] == "approved"
        assert approved["approvedBy"] == str(reviewer_b_id)

        # 5. Activate (approved -> active)
        activate_res = await client.post(
            f"/api/safety/rulesets/{ruleset_id}/activate",
            headers={"X-Test-Clerk-User-Id": reviewer_b_clerk},
            json={"reason": "Go live with v1.0.0"},
        )
        assert activate_res.status_code == 200
        activated = activate_res.json()
        assert activated["status"] == "active"
        assert activated["isActive"] is True

        # Active endpoint returns v1.0.0
        active_res = await client.get(
            "/api/safety/rulesets/active",
            headers={"X-Test-Clerk-User-Id": reviewer_a_clerk},
        )
        assert active_res.status_code == 200
        assert active_res.json()["id"] == ruleset_id

        # Audit logs contain full append-only lifecycle
        logs_res = await client.get(
            f"/api/safety/rulesets/{ruleset_id}/audit-logs",
            headers={"X-Test-Clerk-User-Id": reviewer_a_clerk},
        )
        assert logs_res.status_code == 200
        actions = [entry["action"] for entry in logs_res.json()]
        assert actions == [
            "created_draft",
            "submitted_for_review",
            "approved",
            "activated",
        ]

    # 6. Running seed_dev_clinical_ruleset NEVER overwrites or demotes active approved v1.0.0
    async with session_factory() as session:
        seeded_dev, _ = await seed_dev_clinical_ruleset(
            session,
            settings=_make_test_settings(dev_allow_draft=True),
        )
        assert seeded_dev.version == "0.1.0-dev"
        assert seeded_dev.is_active is False

        still_active = await get_active_clinical_ruleset(
            session,
            settings=_make_test_settings(dev_allow_draft=True),
        )
        assert still_active is not None
        assert still_active.version == "1.0.0"
        assert still_active.status == RulesetStatus.ACTIVE
