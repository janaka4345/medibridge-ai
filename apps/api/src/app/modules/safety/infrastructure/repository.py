"""Async SQLAlchemy repository for Clinical Ruleset governance and seeding."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.safety.domain.errors import (
    DuplicateRulesetVersionError,
    RulesetNotFoundError,
    RulesetValidationError,
)
from app.modules.safety.domain.governance import (
    ALLOWED_DRAFT_MODE_ENVS,
    assert_dev_allow_draft_allowed,
    assert_distinct_clinical_reviewer,
    assert_valid_ruleset_transition,
)
from app.modules.safety.domain.models import (
    ClinicalRulesetAuditEntry,
    ClinicalRulesetPayload,
    ClinicalRulesetRecord,
    RulesetAuditAction,
    RulesetStatus,
    SymptomSpecialtyMapping,
)
from app.modules.safety.infrastructure.orm import (
    ClinicalRulesetAuditLogORM,
    ClinicalRulesetORM,
)
from app.modules.safety.infrastructure.seed_loader import load_dev_seed_ruleset_payload
from app.shared.config import Settings, get_settings


def _to_domain_ruleset(row: ClinicalRulesetORM) -> ClinicalRulesetRecord:
    return ClinicalRulesetRecord(
        id=row.id,
        version=row.version,
        status=RulesetStatus(row.status),
        is_active=row.is_active,
        content_sha256=row.content_sha256,
        payload=ClinicalRulesetPayload.model_validate(row.payload),
        created_by=row.created_by,
        approved_by=row.approved_by,
        change_summary=row.change_summary,
        created_at=row.created_at,
        updated_at=row.updated_at,
        submitted_at=row.submitted_at,
        approved_at=row.approved_at,
        activated_at=row.activated_at,
        archived_at=row.archived_at,
    )


def _to_domain_audit(row: ClinicalRulesetAuditLogORM) -> ClinicalRulesetAuditEntry:
    return ClinicalRulesetAuditEntry(
        id=row.id,
        ruleset_id=row.ruleset_id,
        action=RulesetAuditAction(row.action),
        actor_user_id=row.actor_user_id,
        actor_label=row.actor_label,
        from_status=RulesetStatus(row.from_status) if row.from_status is not None else None,
        to_status=RulesetStatus(row.to_status),
        reason=row.reason,
        created_at=row.created_at,
    )


class ResolvedSpecialty(Protocol):
    @property
    def id(self) -> UUID: ...

    @property
    def code(self) -> str: ...


SpecialtyResolver = Callable[[Sequence[str]], Awaitable[Mapping[str, ResolvedSpecialty]]]


class SafetyRulesetRepository:
    """Persistence and governance lifecycle operations for Clinical Rulesets."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        specialty_resolver: SpecialtyResolver | None = None,
    ) -> None:
        self._session = session
        self._specialty_resolver = specialty_resolver

    async def _hydrate_specialty_ids(
        self,
        payload: ClinicalRulesetPayload,
    ) -> ClinicalRulesetPayload:
        """Resolve every specialty_code via injected catalog resolver and fail fast if unknown."""
        if self._specialty_resolver is None:
            raise RulesetValidationError(
                "A catalog specialty resolver is required to validate and persist "
                "a Clinical Ruleset."
            )
        codes = list(dict.fromkeys(m.specialty_code for m in payload.symptom_specialty_mappings))
        resolved = await self._specialty_resolver(codes)
        missing = [code for code in codes if code not in resolved]
        if missing:
            raise RulesetValidationError(
                "Unknown or unseeded canonical specialty_code(s) in Clinical Ruleset: "
                + ", ".join(sorted(missing))
            )

        hydrated_mappings = tuple(
            SymptomSpecialtyMapping(
                mapping_id=m.mapping_id,
                specialty_code=resolved[m.specialty_code].code,
                specialty_id=resolved[m.specialty_code].id,
                weight=m.weight,
                phrases=m.phrases,
                symptom_tags=m.symptom_tags,
            )
            for m in payload.symptom_specialty_mappings
        )
        return payload.model_copy(update={"symptom_specialty_mappings": hydrated_mappings})

    def _record_audit(
        self,
        *,
        ruleset_id: UUID,
        action: RulesetAuditAction,
        actor_user_id: UUID | None,
        actor_label: str | None,
        from_status: RulesetStatus | None,
        to_status: RulesetStatus,
        reason: str | None = None,
    ) -> None:
        self._session.add(
            ClinicalRulesetAuditLogORM(
                ruleset_id=ruleset_id,
                action=action.value,
                actor_user_id=actor_user_id,
                actor_label=actor_label,
                from_status=from_status.value if from_status is not None else None,
                to_status=to_status.value,
                reason=reason,
            )
        )

    async def create_draft(
        self,
        payload: ClinicalRulesetPayload,
        *,
        created_by: UUID,
        change_summary: str | None = None,
    ) -> ClinicalRulesetRecord:
        hydrated = await self._hydrate_specialty_ids(payload)
        row = ClinicalRulesetORM(
            version=hydrated.version,
            status=RulesetStatus.DRAFT.value,
            is_active=False,
            content_sha256=hydrated.content_sha256(),
            payload=hydrated.model_dump(mode="json", by_alias=True),
            created_by=created_by,
            approved_by=None,
            change_summary=change_summary,
        )
        self._session.add(row)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateRulesetVersionError(
                f"Clinical Ruleset version {hydrated.version!r} already exists."
            ) from exc

        self._record_audit(
            ruleset_id=row.id,
            action=RulesetAuditAction.CREATED_DRAFT,
            actor_user_id=created_by,
            actor_label=None,
            from_status=None,
            to_status=RulesetStatus.DRAFT,
            reason=change_summary,
        )
        await self._session.commit()
        await self._session.refresh(row)
        return _to_domain_ruleset(row)

    async def get_ruleset(self, ruleset_id: UUID) -> ClinicalRulesetRecord:
        row = await self._session.get(ClinicalRulesetORM, ruleset_id)
        if row is None:
            raise RulesetNotFoundError(f"Clinical Ruleset {ruleset_id} not found.")
        return _to_domain_ruleset(row)

    async def list_rulesets(self) -> list[ClinicalRulesetRecord]:
        stmt = select(ClinicalRulesetORM).order_by(ClinicalRulesetORM.created_at.desc())
        rows = (await self._session.scalars(stmt)).all()
        return [_to_domain_ruleset(row) for row in rows]

    async def get_active_ruleset(
        self,
        *,
        settings: Settings | None = None,
    ) -> ClinicalRulesetRecord | None:
        """Return the currently active ruleset, enforcing fail-closed draft mode rules."""
        effective_settings = settings or get_settings()
        assert_dev_allow_draft_allowed(
            effective_settings.app_env,
            effective_settings.dev_allow_draft,
        )

        stmt = select(ClinicalRulesetORM).where(ClinicalRulesetORM.is_active.is_(True)).limit(1)
        row = await self._session.scalar(stmt)
        if row is None:
            return None

        record = _to_domain_ruleset(row)
        if record.status == RulesetStatus.DRAFT:
            if not (
                effective_settings.dev_allow_draft
                and effective_settings.app_env in ALLOWED_DRAFT_MODE_ENVS
            ):
                return None
            return record
        if record.status == RulesetStatus.ACTIVE:
            return record
        return None

    async def submit_for_review(
        self,
        ruleset_id: UUID,
        *,
        actor_user_id: UUID,
        reason: str | None = None,
    ) -> ClinicalRulesetRecord:
        row = await self._session.get(ClinicalRulesetORM, ruleset_id)
        if row is None:
            raise RulesetNotFoundError(f"Clinical Ruleset {ruleset_id} not found.")
        current = RulesetStatus(row.status)
        assert_valid_ruleset_transition(current, RulesetStatus.IN_REVIEW)

        now = datetime.now(UTC)
        row.status = RulesetStatus.IN_REVIEW.value
        row.submitted_at = now
        row.updated_at = now
        self._record_audit(
            ruleset_id=row.id,
            action=RulesetAuditAction.SUBMITTED_FOR_REVIEW,
            actor_user_id=actor_user_id,
            actor_label=None,
            from_status=current,
            to_status=RulesetStatus.IN_REVIEW,
            reason=reason,
        )
        await self._session.commit()
        await self._session.refresh(row)
        return _to_domain_ruleset(row)

    async def approve_ruleset(
        self,
        ruleset_id: UUID,
        *,
        approved_by: UUID,
        reason: str | None = None,
    ) -> ClinicalRulesetRecord:
        row = await self._session.get(ClinicalRulesetORM, ruleset_id)
        if row is None:
            raise RulesetNotFoundError(f"Clinical Ruleset {ruleset_id} not found.")
        current = RulesetStatus(row.status)
        assert_valid_ruleset_transition(current, RulesetStatus.APPROVED)
        assert_distinct_clinical_reviewer(row.created_by, approved_by)

        now = datetime.now(UTC)
        row.status = RulesetStatus.APPROVED.value
        row.approved_by = approved_by
        row.approved_at = now
        row.updated_at = now
        self._record_audit(
            ruleset_id=row.id,
            action=RulesetAuditAction.APPROVED,
            actor_user_id=approved_by,
            actor_label=None,
            from_status=current,
            to_status=RulesetStatus.APPROVED,
            reason=reason,
        )
        await self._session.commit()
        await self._session.refresh(row)
        return _to_domain_ruleset(row)

    async def activate_ruleset(
        self,
        ruleset_id: UUID,
        *,
        actor_user_id: UUID,
        reason: str | None = None,
    ) -> ClinicalRulesetRecord:
        row = await self._session.get(ClinicalRulesetORM, ruleset_id)
        if row is None:
            raise RulesetNotFoundError(f"Clinical Ruleset {ruleset_id} not found.")
        current = RulesetStatus(row.status)
        assert_valid_ruleset_transition(current, RulesetStatus.ACTIVE)

        now = datetime.now(UTC)
        # Deactivate & archive any currently active ruleset first
        active_stmt = select(ClinicalRulesetORM).where(ClinicalRulesetORM.is_active.is_(True))
        prior_actives = (await self._session.scalars(active_stmt)).all()
        for prior in prior_actives:
            if prior.id == row.id:
                continue
            prior_status = RulesetStatus(prior.status)
            prior.is_active = False
            prior.status = RulesetStatus.ARCHIVED.value
            prior.archived_at = now
            prior.updated_at = now
            self._record_audit(
                ruleset_id=prior.id,
                action=RulesetAuditAction.ARCHIVED,
                actor_user_id=actor_user_id,
                actor_label=None,
                from_status=prior_status,
                to_status=RulesetStatus.ARCHIVED,
                reason=f"Replaced by activation of version {row.version}",
            )
        await self._session.flush()

        row.status = RulesetStatus.ACTIVE.value
        row.is_active = True
        row.activated_at = now
        row.updated_at = now
        self._record_audit(
            ruleset_id=row.id,
            action=RulesetAuditAction.ACTIVATED,
            actor_user_id=actor_user_id,
            actor_label=None,
            from_status=current,
            to_status=RulesetStatus.ACTIVE,
            reason=reason,
        )
        await self._session.commit()
        await self._session.refresh(row)
        return _to_domain_ruleset(row)

    async def list_audit_logs(self, ruleset_id: UUID) -> list[ClinicalRulesetAuditEntry]:
        # Verify ruleset exists
        row = await self._session.get(ClinicalRulesetORM, ruleset_id)
        if row is None:
            raise RulesetNotFoundError(f"Clinical Ruleset {ruleset_id} not found.")
        stmt = (
            select(ClinicalRulesetAuditLogORM)
            .where(ClinicalRulesetAuditLogORM.ruleset_id == ruleset_id)
            .order_by(ClinicalRulesetAuditLogORM.created_at.asc())
        )
        logs = (await self._session.scalars(stmt)).all()
        return [_to_domain_audit(log) for log in logs]

    async def seed_dev_ruleset(
        self,
        *,
        settings: Settings | None = None,
        payload: ClinicalRulesetPayload | None = None,
    ) -> tuple[ClinicalRulesetRecord, bool]:
        """Idempotently seed ruleset_v0_1_0_dev.json without overwriting active approved rulesets.

        Auto-activates as draft ONLY when APP_ENV in {'local', 'dev', 'test'},
        dev_allow_draft=True, and no active ruleset currently exists.
        """
        effective_settings = settings or get_settings()
        assert_dev_allow_draft_allowed(
            effective_settings.app_env,
            effective_settings.dev_allow_draft,
        )

        raw_payload = payload or load_dev_seed_ruleset_payload()
        hydrated = await self._hydrate_specialty_ids(raw_payload)
        content_hash = hydrated.content_sha256()

        # Check if this version already exists
        existing_stmt = select(ClinicalRulesetORM).where(
            ClinicalRulesetORM.version == hydrated.version
        )
        existing = await self._session.scalar(existing_stmt)

        # Check whether ANY active ruleset already exists
        active_stmt = select(ClinicalRulesetORM).where(ClinicalRulesetORM.is_active.is_(True))
        existing_active = await self._session.scalar(active_stmt)

        can_auto_activate_draft = (
            effective_settings.app_env in ALLOWED_DRAFT_MODE_ENVS
            and effective_settings.dev_allow_draft
            and existing_active is None
        )

        if existing is not None:
            # Never overwrite an approved/active/archived ruleset
            if existing.status != RulesetStatus.DRAFT.value:
                return _to_domain_ruleset(existing), False
            # Same version + same content hash -> pure no-op unless draft activation is needed
            if existing.content_sha256 == content_hash:
                if can_auto_activate_draft and not existing.is_active:
                    now = datetime.now(UTC)
                    existing.is_active = True
                    existing.activated_at = now
                    existing.updated_at = now
                    self._record_audit(
                        ruleset_id=existing.id,
                        action=RulesetAuditAction.SEEDED_DEV_DRAFT,
                        actor_user_id=None,
                        actor_label="system_seed",
                        from_status=RulesetStatus.DRAFT,
                        to_status=RulesetStatus.DRAFT,
                        reason="Auto-activated existing dev draft ruleset in dev_allow_draft mode",
                    )
                    await self._session.commit()
                    await self._session.refresh(existing)
                    return _to_domain_ruleset(existing), True
                return _to_domain_ruleset(existing), False

            # Update unapproved dev draft payload if content changed
            now = datetime.now(UTC)
            existing.payload = hydrated.model_dump(mode="json", by_alias=True)
            existing.content_sha256 = content_hash
            existing.updated_at = now
            if can_auto_activate_draft:
                existing.is_active = True
                existing.activated_at = now
            self._record_audit(
                ruleset_id=existing.id,
                action=RulesetAuditAction.SEEDED_DEV_DRAFT,
                actor_user_id=None,
                actor_label="system_seed",
                from_status=RulesetStatus.DRAFT,
                to_status=RulesetStatus.DRAFT,
                reason="Updated unapproved dev draft ruleset payload from seed",
            )
            await self._session.commit()
            await self._session.refresh(existing)
            return _to_domain_ruleset(existing), True

        now = datetime.now(UTC)
        new_row = ClinicalRulesetORM(
            version=hydrated.version,
            status=RulesetStatus.DRAFT.value,
            is_active=can_auto_activate_draft,
            content_sha256=content_hash,
            payload=hydrated.model_dump(mode="json", by_alias=True),
            created_by=None,
            approved_by=None,
            change_summary="Initial v0.1.0-dev draft Clinical Ruleset seed",
            activated_at=now if can_auto_activate_draft else None,
        )
        self._session.add(new_row)
        await self._session.flush()
        self._record_audit(
            ruleset_id=new_row.id,
            action=RulesetAuditAction.SEEDED_DEV_DRAFT,
            actor_user_id=None,
            actor_label="system_seed",
            from_status=None,
            to_status=RulesetStatus.DRAFT,
            reason=(
                "Seeded and auto-activated dev draft ruleset"
                if can_auto_activate_draft
                else "Seeded inactive dev draft ruleset (active ruleset exists or draft mode off)"
            ),
        )
        await self._session.commit()
        await self._session.refresh(new_row)
        return _to_domain_ruleset(new_row), True
