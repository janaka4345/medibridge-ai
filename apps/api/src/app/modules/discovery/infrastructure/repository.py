"""Persistence repository for discovery_threads, discovery_turns, and saved_doctors."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.discovery.domain.models import (
    DegradedCardPayload,
    EntryModeStr,
    IntakeCardPayload,
    SafetyCardPayload,
    ShortlistCardPayload,
    SpecialtiesCardPayload,
)
from app.modules.discovery.domain.xml_isolation import generate_uuid7
from app.modules.discovery.infrastructure.orm import (
    DiscoveryThreadORM,
    DiscoveryTurnORM,
    SavedDoctorORM,
)


@dataclass(frozen=True, slots=True)
class ThreadSummaryRecord:
    id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None
    turn_count: int
    last_safety_outcome: str | None


class DiscoveryRepository:
    """Async repository for discovery threads, persisted turns, guest transfer, and bookmarks."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_thread(
        self,
        *,
        thread_id: UUID | None = None,
        user_id: UUID | None = None,
        guest_session_id: UUID | None = None,
        expires_at: datetime | None = None,
        title: str | None = None,
    ) -> DiscoveryThreadORM:
        if (user_id is None) == (guest_session_id is None):
            raise ValueError("Exactly one of user_id or guest_session_id must be provided")
        row = DiscoveryThreadORM(
            id=thread_id or generate_uuid7(),
            user_id=user_id,
            guest_session_id=guest_session_id,
            expires_at=expires_at,
            title=title,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return row

    async def get_owned_thread(
        self,
        thread_id: UUID,
        *,
        user_id: UUID | None = None,
        guest_session_id: UUID | None = None,
    ) -> DiscoveryThreadORM | None:
        if (user_id is None) == (guest_session_id is None):
            return None
        stmt = select(DiscoveryThreadORM).where(
            DiscoveryThreadORM.id == thread_id,
            DiscoveryThreadORM.deleted_at.is_(None),
        )
        if user_id is not None:
            stmt = stmt.where(DiscoveryThreadORM.user_id == user_id)
        else:
            stmt = stmt.where(DiscoveryThreadORM.guest_session_id == guest_session_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create_owned_thread(
        self,
        thread_id: UUID,
        *,
        user_id: UUID | None = None,
        guest_session_id: UUID | None = None,
        expires_at: datetime | None = None,
        title: str | None = None,
    ) -> DiscoveryThreadORM | None:
        """Return owned active thread, create if absent, or None if owned by another actor."""
        if (user_id is None) == (guest_session_id is None):
            raise ValueError("Exactly one of user_id or guest_session_id must be provided")

        existing = await self._session.get(DiscoveryThreadORM, thread_id)
        if existing is not None:
            if existing.deleted_at is not None:
                return None
            if user_id is not None and existing.user_id == user_id:
                return existing
            if guest_session_id is not None and existing.guest_session_id == guest_session_id:
                return existing
            return None

        return await self.create_thread(
            thread_id=thread_id,
            user_id=user_id,
            guest_session_id=guest_session_id,
            expires_at=expires_at,
            title=title,
        )

    async def list_user_threads(self, user_id: UUID) -> list[ThreadSummaryRecord]:
        threads_result = await self._session.execute(
            select(DiscoveryThreadORM)
            .where(
                DiscoveryThreadORM.user_id == user_id,
                DiscoveryThreadORM.deleted_at.is_(None),
            )
            .order_by(DiscoveryThreadORM.updated_at.desc(), DiscoveryThreadORM.created_at.desc())
        )
        threads = list(threads_result.scalars().all())
        if not threads:
            return []

        thread_ids = [t.id for t in threads]
        turns_result = await self._session.execute(
            select(
                DiscoveryTurnORM.thread_id,
                DiscoveryTurnORM.turn_index,
                DiscoveryTurnORM.safety_payload,
            )
            .where(DiscoveryTurnORM.thread_id.in_(thread_ids))
            .order_by(DiscoveryTurnORM.thread_id, DiscoveryTurnORM.turn_index.asc())
        )
        counts: dict[UUID, int] = {}
        last_outcomes: dict[UUID, str | None] = {}
        for tid, _turn_index, safety_payload in turns_result.all():
            counts[tid] = counts.get(tid, 0) + 1
            if isinstance(safety_payload, dict):
                outcome = safety_payload.get("outcome")
                last_outcomes[tid] = str(outcome) if outcome is not None else None

        return [
            ThreadSummaryRecord(
                id=t.id,
                title=t.title,
                created_at=t.created_at,
                updated_at=t.updated_at,
                expires_at=t.expires_at,
                turn_count=counts.get(t.id, 0),
                last_safety_outcome=last_outcomes.get(t.id),
            )
            for t in threads
        ]

    async def list_thread_turns(self, thread_id: UUID) -> list[DiscoveryTurnORM]:
        result = await self._session.execute(
            select(DiscoveryTurnORM)
            .where(DiscoveryTurnORM.thread_id == thread_id)
            .order_by(DiscoveryTurnORM.turn_index.asc())
        )
        return list(result.scalars().all())

    async def get_latest_turn(self, thread_id: UUID) -> DiscoveryTurnORM | None:
        result = await self._session.execute(
            select(DiscoveryTurnORM)
            .where(DiscoveryTurnORM.thread_id == thread_id)
            .order_by(DiscoveryTurnORM.turn_index.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def record_turn(
        self,
        *,
        thread_id: UUID,
        entry_mode: EntryModeStr,
        user_message: str,
        safety: SafetyCardPayload,
        intake_card: IntakeCardPayload,
        specialties: SpecialtiesCardPayload | None,
        shortlist: ShortlistCardPayload | None,
        degraded: DegradedCardPayload | None,
        assistant_text: str,
        ruleset_version: str | None,
        guardrail_passed: bool,
        guardrail_retried: bool,
        auto_title: str | None = None,
    ) -> DiscoveryTurnORM:
        thread_result = await self._session.execute(
            select(DiscoveryThreadORM).where(DiscoveryThreadORM.id == thread_id).with_for_update()
        )
        thread = thread_result.scalar_one()

        max_idx_result = await self._session.execute(
            select(func.max(DiscoveryTurnORM.turn_index)).where(
                DiscoveryTurnORM.thread_id == thread_id
            )
        )
        next_index = int(max_idx_result.scalar() or 0) + 1

        turn = DiscoveryTurnORM(
            id=generate_uuid7(),
            thread_id=thread_id,
            turn_index=next_index,
            entry_mode=entry_mode,
            user_message=user_message,
            safety_payload=safety.model_dump(mode="json"),
            intake_payload=intake_card.model_dump(mode="json"),
            specialties_payload=(
                specialties.model_dump(mode="json") if specialties is not None else None
            ),
            shortlist_payload=shortlist.model_dump(mode="json") if shortlist is not None else None,
            degraded_payload=degraded.model_dump(mode="json") if degraded is not None else None,
            assistant_text=assistant_text,
            ruleset_version=ruleset_version,
            guardrail_passed=guardrail_passed,
            guardrail_retried=guardrail_retried,
        )
        self._session.add(turn)

        now = datetime.now(UTC)
        thread.updated_at = now
        if thread.title is None and auto_title:
            thread.title = auto_title[:255]

        await self._session.commit()
        await self._session.refresh(turn)
        return turn

    async def soft_delete_thread(self, thread_id: UUID, *, user_id: UUID) -> bool:
        thread = await self.get_owned_thread(thread_id, user_id=user_id)
        if thread is None:
            return False
        now = datetime.now(UTC)
        thread.deleted_at = now
        thread.updated_at = now
        await self._session.commit()
        return True

    async def transfer_guest_threads_to_user(
        self,
        *,
        guest_session_id: UUID,
        user_id: UUID,
        commit: bool = False,
    ) -> list[UUID]:
        """Reassign all active guest threads to `user_id` and clear TTL within caller's tx."""
        now = datetime.now(UTC)
        stmt = (
            update(DiscoveryThreadORM)
            .where(
                DiscoveryThreadORM.guest_session_id == guest_session_id,
                DiscoveryThreadORM.deleted_at.is_(None),
            )
            .values(
                user_id=user_id,
                guest_session_id=None,
                expires_at=None,
                updated_at=now,
            )
            .returning(DiscoveryThreadORM.id)
        )
        result = await self._session.execute(stmt)
        transferred_ids = list(result.scalars().all())
        if commit:
            await self._session.commit()
        return transferred_ids

    async def list_saved_doctors(self, user_id: UUID) -> list[SavedDoctorORM]:
        result = await self._session.execute(
            select(SavedDoctorORM)
            .where(SavedDoctorORM.user_id == user_id)
            .order_by(SavedDoctorORM.created_at.desc())
        )
        return list(result.scalars().all())

    async def save_doctor(
        self,
        *,
        user_id: UUID,
        doctor_id: UUID,
        note: str | None = None,
    ) -> tuple[SavedDoctorORM, bool]:
        existing_result = await self._session.execute(
            select(SavedDoctorORM).where(
                SavedDoctorORM.user_id == user_id,
                SavedDoctorORM.doctor_id == doctor_id,
            )
        )
        existing = existing_result.scalar_one_or_none()
        if existing is not None:
            if note is not None and existing.note != note:
                existing.note = note
                await self._session.commit()
                await self._session.refresh(existing)
            return existing, False

        row = SavedDoctorORM(
            id=generate_uuid7(),
            user_id=user_id,
            doctor_id=doctor_id,
            note=note,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return row, True

    async def delete_saved_doctor(self, *, user_id: UUID, doctor_id: UUID) -> bool:
        result = await self._session.execute(
            delete(SavedDoctorORM)
            .where(
                SavedDoctorORM.user_id == user_id,
                SavedDoctorORM.doctor_id == doctor_id,
            )
            .returning(SavedDoctorORM.id)
        )
        deleted = result.scalar_one_or_none() is not None
        await self._session.commit()
        return deleted
