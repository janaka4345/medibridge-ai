from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ingestion.application.ports import CatalogGateway
from app.modules.ingestion.domain.errors import (
    InvalidIngestionStateError,
    StagedChangeNotFoundError,
)
from app.modules.ingestion.domain.models import (
    StagedChange,
    StagedChangeReviewStatus,
    StagedEntityType,
)
from app.modules.ingestion.infrastructure.repository import IngestionRepository


class StagedChangeReviewService:
    """Executes explicit Catalog Admin approve/merge/reject actions via CatalogGateway."""

    def __init__(self, session: AsyncSession, catalog: CatalogGateway) -> None:
        self._session = session
        self._repo = IngestionRepository(session)
        self._catalog = catalog

    async def _require_pending_change(self, change_id: UUID) -> StagedChange:
        change = await self._repo.get_staged_change_by_id(change_id)
        if change is None:
            raise StagedChangeNotFoundError(f"StagedChange '{change_id}' not found")
        if change.review_status != StagedChangeReviewStatus.PENDING:
            raise InvalidIngestionStateError(
                f"StagedChange '{change_id}' is already '{change.review_status.value}'"
            )
        return change

    async def _resolve_source_and_create_aliases(
        self,
        *,
        change: StagedChange,
        actor_user_id: UUID,
        reason: str,
        action_label: str,
        base_codes: Sequence[str],
        new_specialty_aliases: Sequence[tuple[str, str]],
    ) -> tuple[str, list[str]]:
        source = await self._repo.get_data_source_by_id(change.source_id)
        source_label = source.name if source is not None else "Hospital Directory"
        source_hint = source.code if source is not None else None
        mapped_codes = list(base_codes)
        for alias_label, specialty_code in new_specialty_aliases:
            await self._catalog.create_specialty_alias(
                actor_user_id=actor_user_id,
                specialty_code=specialty_code,
                alias=alias_label,
                source_hint=source_hint,
                reason=f"Mapped during staged change {action_label}: {reason}",
            )
            if specialty_code not in mapped_codes:
                mapped_codes.append(specialty_code)
        return source_label, mapped_codes

    async def approve_staged_change(
        self,
        change_id: UUID,
        *,
        actor_user_id: UUID,
        reason: str,
        specialty_codes_override: Sequence[str] | None = None,
        new_specialty_aliases: Sequence[tuple[str, str]] = (),
    ) -> StagedChange:
        change = await self._require_pending_change(change_id)
        payload = change.proposed_payload
        base_codes = (
            specialty_codes_override
            if specialty_codes_override is not None
            else change.resolved_specialty_codes
        )
        source_label, mapped_codes = await self._resolve_source_and_create_aliases(
            change=change,
            actor_user_id=actor_user_id,
            reason=reason,
            action_label="approval",
            base_codes=base_codes,
            new_specialty_aliases=new_specialty_aliases,
        )

        if change.entity_type == StagedEntityType.DOCTOR_PROFILE:
            if not mapped_codes:
                raise InvalidIngestionStateError(
                    "At least one resolved specialty code is required to approve a doctor profile"
                )
            applied_id = await self._catalog.apply_approved_doctor(
                actor_user_id=actor_user_id,
                source_id=change.source_id,
                source_label=source_label,
                external_source_key=change.external_source_key,
                source_url=str(payload.get("source_url") or ""),
                matched_doctor_id=change.matched_entity_id,
                canonical_name=str(payload.get("canonical_name") or ""),
                title=payload.get("title"),
                qualifications_text=payload.get("qualifications_raw"),
                photo_url=payload.get("photo_url"),
                slmc_number=payload.get("slmc_number"),
                specialty_codes=mapped_codes,
                hospital_name=payload.get("hospital_name"),
                branch_name=payload.get("branch_name"),
                booking_url=payload.get("booking_url"),
                observed_at=datetime.now(UTC),
                reason=reason,
            )
        else:
            applied_id = await self._catalog.apply_approved_hospital(
                actor_user_id=actor_user_id,
                matched_hospital_id=change.matched_entity_id,
                hospital_name=str(payload.get("hospital_name") or ""),
                branch_name=payload.get("branch_name"),
                address=payload.get("address"),
                city=payload.get("city"),
                district=payload.get("district"),
                phone=payload.get("phone"),
                website_url=payload.get("website_url"),
                default_booking_url=payload.get("default_booking_url"),
                reason=reason,
            )

        return await self._repo.mark_staged_change_reviewed(
            change_id,
            review_status=StagedChangeReviewStatus.APPROVED,
            reviewed_by_user_id=actor_user_id,
            review_reason=reason,
            applied_entity_id=applied_id,
        )

    async def merge_staged_change(
        self,
        change_id: UUID,
        *,
        target_doctor_id: UUID,
        actor_user_id: UUID,
        reason: str,
        new_specialty_aliases: Sequence[tuple[str, str]] = (),
    ) -> StagedChange:
        change = await self._require_pending_change(change_id)
        if change.entity_type != StagedEntityType.DOCTOR_PROFILE:
            raise InvalidIngestionStateError(
                "Merge action is only supported for doctor_profile staged changes"
            )
        payload = change.proposed_payload
        source_label, mapped_codes = await self._resolve_source_and_create_aliases(
            change=change,
            actor_user_id=actor_user_id,
            reason=reason,
            action_label="merge",
            base_codes=change.resolved_specialty_codes,
            new_specialty_aliases=new_specialty_aliases,
        )

        applied_id = await self._catalog.apply_merged_doctor(
            actor_user_id=actor_user_id,
            target_doctor_id=target_doctor_id,
            source_id=change.source_id,
            source_label=source_label,
            external_source_key=change.external_source_key,
            source_url=str(payload.get("source_url") or ""),
            title=payload.get("title"),
            qualifications_text=payload.get("qualifications_raw"),
            photo_url=payload.get("photo_url"),
            slmc_number=payload.get("slmc_number"),
            specialty_codes=mapped_codes,
            hospital_name=payload.get("hospital_name"),
            branch_name=payload.get("branch_name"),
            booking_url=payload.get("booking_url"),
            observed_at=datetime.now(UTC),
            reason=reason,
        )

        return await self._repo.mark_staged_change_reviewed(
            change_id,
            review_status=StagedChangeReviewStatus.MERGED,
            reviewed_by_user_id=actor_user_id,
            review_reason=reason,
            applied_entity_id=applied_id,
        )

    async def reject_staged_change(
        self,
        change_id: UUID,
        *,
        actor_user_id: UUID,
        reason: str,
    ) -> StagedChange:
        await self._require_pending_change(change_id)
        return await self._repo.mark_staged_change_reviewed(
            change_id,
            review_status=StagedChangeReviewStatus.REJECTED,
            reviewed_by_user_id=actor_user_id,
            review_reason=reason,
            applied_entity_id=None,
        )
