from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.domain.models import (
    ConsentRecordInfo,
    GuestSessionInfo,
    GuestTransferClaimStatus,
    IdentityUser,
    Role,
    RoleAuditAction,
    RoleAuditEntry,
)
from app.modules.identity.domain.rbac import validate_staff_role_transition
from app.modules.identity.infrastructure.orm import (
    ConsentRecordORM,
    GuestSessionORM,
    RoleAuditLogORM,
    UserORM,
)
from app.shared.exceptions import NotFoundError


def _to_user(row: UserORM) -> IdentityUser:
    return IdentityUser(
        id=row.id,
        clerk_user_id=row.clerk_user_id,
        role=Role(row.role),
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_guest_session(row: GuestSessionORM) -> GuestSessionInfo:
    return GuestSessionInfo(
        id=row.id,
        expires_at=row.expires_at,
        transferred_to_user_id=row.transferred_to_user_id,
        created_at=row.created_at,
    )


def _to_consent_record(row: ConsentRecordORM) -> ConsentRecordInfo:
    return ConsentRecordInfo(
        id=row.id,
        user_id=row.user_id,
        guest_session_id=row.guest_session_id,
        consent_version=row.consent_version,
        disclaimer_accepted=row.disclaimer_accepted,
        health_context_accepted=row.health_context_accepted,
        accepted_at=row.accepted_at,
    )


def _to_role_audit(row: RoleAuditLogORM) -> RoleAuditEntry:
    return RoleAuditEntry(
        id=row.id,
        actor_user_id=row.actor_user_id,
        target_user_id=row.target_user_id,
        previous_role=Role(row.previous_role),
        new_role=Role(row.new_role),
        action=RoleAuditAction(row.action),
        reason=row.reason,
        created_at=row.created_at,
    )


class IdentityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_user_by_clerk_id(self, clerk_user_id: str) -> IdentityUser | None:
        result = await self._session.execute(
            select(UserORM).where(UserORM.clerk_user_id == clerk_user_id)
        )
        row = result.scalar_one_or_none()
        return _to_user(row) if row is not None else None

    async def get_or_provision_user(self, clerk_user_id: str) -> IdentityUser:
        existing = await self.get_user_by_clerk_id(clerk_user_id)
        if existing is not None:
            return existing

        now = datetime.now(UTC)
        stmt = (
            pg_insert(UserORM)
            .values(
                id=uuid4(),
                clerk_user_id=clerk_user_id,
                role=Role.PATIENT.value,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(index_elements=["clerk_user_id"])
        )
        await self._session.execute(stmt)
        await self._session.commit()

        user = await self.get_user_by_clerk_id(clerk_user_id)
        if user is None:  # pragma: no cover - impossible after upsert
            raise RuntimeError(f"Failed to provision user for clerk_user_id={clerk_user_id!r}")
        return user

    async def deactivate_user_by_clerk_id(self, clerk_user_id: str) -> IdentityUser | None:
        result = await self._session.execute(
            select(UserORM).where(UserORM.clerk_user_id == clerk_user_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None

        row.is_active = False
        row.updated_at = datetime.now(UTC)
        await self._session.commit()
        await self._session.refresh(row)
        return _to_user(row)

    async def assign_role(
        self,
        *,
        actor_user_id: UUID | None,
        target_user_id: UUID,
        new_role: Role,
        reason: str,
    ) -> tuple[IdentityUser, RoleAuditEntry]:
        row = await self._session.get(UserORM, target_user_id)
        if row is None:
            raise NotFoundError(f"User {target_user_id} not found.")

        previous_role = Role(row.role)
        action = validate_staff_role_transition(previous_role, new_role)

        now = datetime.now(UTC)
        row.role = new_role.value
        row.updated_at = now

        audit_row = RoleAuditLogORM(
            id=uuid4(),
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            previous_role=previous_role.value,
            new_role=new_role.value,
            action=action.value,
            reason=reason,
            created_at=now,
        )
        self._session.add(audit_row)
        await self._session.commit()
        await self._session.refresh(row)
        await self._session.refresh(audit_row)
        return _to_user(row), _to_role_audit(audit_row)

    async def list_role_audit_logs(self, target_user_id: UUID) -> list[RoleAuditEntry]:
        result = await self._session.execute(
            select(RoleAuditLogORM)
            .where(RoleAuditLogORM.target_user_id == target_user_id)
            .order_by(RoleAuditLogORM.created_at.desc())
        )
        return [_to_role_audit(row) for row in result.scalars().all()]

    async def create_guest_session(
        self,
        *,
        session_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> GuestSessionInfo:
        row = GuestSessionORM(
            id=session_id,
            token_hash=token_hash,
            expires_at=expires_at,
            transferred_to_user_id=None,
            created_at=datetime.now(UTC),
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return _to_guest_session(row)

    async def get_active_guest_session(
        self,
        *,
        session_id: UUID,
        token_hash: str,
        now: datetime | None = None,
    ) -> GuestSessionInfo | None:
        reference = now or datetime.now(UTC)
        result = await self._session.execute(
            select(GuestSessionORM).where(
                GuestSessionORM.id == session_id,
                GuestSessionORM.token_hash == token_hash,
                GuestSessionORM.expires_at > reference,
            )
        )
        row = result.scalar_one_or_none()
        return _to_guest_session(row) if row is not None else None

    async def record_consent(
        self,
        *,
        user_id: UUID | None,
        guest_session_id: UUID | None,
        consent_version: str,
        disclaimer_accepted: bool,
        health_context_accepted: bool,
    ) -> ConsentRecordInfo:
        if (user_id is None) == (guest_session_id is None):
            raise ValueError("Exactly one of user_id or guest_session_id must be provided.")

        now = datetime.now(UTC)
        if user_id is not None:
            existing_q = select(ConsentRecordORM).where(
                ConsentRecordORM.user_id == user_id,
                ConsentRecordORM.consent_version == consent_version,
            )
        else:
            existing_q = select(ConsentRecordORM).where(
                ConsentRecordORM.guest_session_id == guest_session_id,
                ConsentRecordORM.consent_version == consent_version,
            )

        existing = (await self._session.execute(existing_q)).scalar_one_or_none()
        if existing is not None:
            existing.disclaimer_accepted = disclaimer_accepted
            existing.health_context_accepted = health_context_accepted
            existing.accepted_at = now
            await self._session.commit()
            await self._session.refresh(existing)
            return _to_consent_record(existing)

        row = ConsentRecordORM(
            id=uuid4(),
            user_id=user_id,
            guest_session_id=guest_session_id,
            consent_version=consent_version,
            disclaimer_accepted=disclaimer_accepted,
            health_context_accepted=health_context_accepted,
            accepted_at=now,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return _to_consent_record(row)

    async def get_latest_consent(
        self,
        *,
        user_id: UUID | None,
        guest_session_id: UUID | None,
    ) -> ConsentRecordInfo | None:
        if user_id is not None:
            stmt = (
                select(ConsentRecordORM)
                .where(ConsentRecordORM.user_id == user_id)
                .order_by(ConsentRecordORM.accepted_at.desc())
                .limit(1)
            )
        elif guest_session_id is not None:
            stmt = (
                select(ConsentRecordORM)
                .where(ConsentRecordORM.guest_session_id == guest_session_id)
                .order_by(ConsentRecordORM.accepted_at.desc())
                .limit(1)
            )
        else:
            return None

        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_consent_record(row) if row is not None else None

    async def find_expired_guest_session_ids(self, *, now: datetime | None = None) -> list[UUID]:
        reference = now or datetime.now(UTC)
        result = await self._session.execute(
            select(GuestSessionORM.id).where(GuestSessionORM.expires_at <= reference)
        )
        return list(result.scalars().all())

    async def delete_guest_sessions(self, session_ids: Sequence[UUID]) -> int:
        if not session_ids:
            return 0
        result = await self._session.execute(
            delete(GuestSessionORM)
            .where(GuestSessionORM.id.in_(list(session_ids)))
            .returning(GuestSessionORM.id)
        )
        deleted_ids = list(result.scalars().all())
        await self._session.commit()
        return len(deleted_ids)

    async def claim_guest_session_for_transfer(
        self,
        *,
        session_id: UUID,
        token_hash: str,
        target_user_id: UUID,
        now: datetime | None = None,
    ) -> tuple[GuestTransferClaimStatus, GuestSessionInfo | None]:
        """Lock and claim an unexpired, untransferred GuestSession within the caller's transaction.

        Does NOT commit so the caller can atomically transfer owned resources before committing.
        """
        reference = now or datetime.now(UTC)
        result = await self._session.execute(
            select(GuestSessionORM)
            .where(
                GuestSessionORM.id == session_id,
                GuestSessionORM.token_hash == token_hash,
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            return ("not_found", None)
        if row.transferred_to_user_id is not None:
            return ("already_transferred", _to_guest_session(row))
        if row.expires_at <= reference:
            return ("expired", _to_guest_session(row))

        row.transferred_to_user_id = target_user_id
        await self._session.flush()
        return ("claimed", _to_guest_session(row))
