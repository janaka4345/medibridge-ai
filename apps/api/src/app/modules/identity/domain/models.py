from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

GuestTransferClaimStatus = Literal["claimed", "not_found", "expired", "already_transferred"]


class Role(StrEnum):
    PATIENT = "patient"
    CATALOG_ADMINISTRATOR = "catalog_administrator"
    CLINICAL_REVIEWER = "clinical_reviewer"
    PLATFORM_OPERATOR = "platform_operator"


class RoleAuditAction(StrEnum):
    GRANT = "grant"
    REVOKE = "revoke"


STAFF_ROLES: frozenset[Role] = frozenset(
    {
        Role.CATALOG_ADMINISTRATOR,
        Role.CLINICAL_REVIEWER,
        Role.PLATFORM_OPERATOR,
    }
)


@dataclass(frozen=True, slots=True)
class IdentityUser:
    id: UUID
    clerk_user_id: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @property
    def staff_role(self) -> Role | None:
        return None if self.role == Role.PATIENT else self.role

    @property
    def roles(self) -> frozenset[Role]:
        if self.role == Role.PATIENT:
            return frozenset({Role.PATIENT})
        return frozenset({Role.PATIENT, self.role})


@dataclass(frozen=True, slots=True)
class GuestSessionInfo:
    id: UUID
    expires_at: datetime
    transferred_to_user_id: UUID | None
    created_at: datetime

    def is_expired(self, now: datetime | None = None) -> bool:
        reference = now or datetime.now(UTC)
        return self.expires_at <= reference


@dataclass(frozen=True, slots=True)
class ConsentRecordInfo:
    id: UUID
    user_id: UUID | None
    guest_session_id: UUID | None
    consent_version: str
    disclaimer_accepted: bool
    health_context_accepted: bool
    accepted_at: datetime


@dataclass(frozen=True, slots=True)
class ConsentStatus:
    active_version: str
    accepted_version: str | None
    is_accepted: bool
    accepted_at: datetime | None


@dataclass(frozen=True, slots=True)
class RoleAuditEntry:
    id: UUID
    actor_user_id: UUID | None
    target_user_id: UUID
    previous_role: Role
    new_role: Role
    action: RoleAuditAction
    reason: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ActorContext:
    user: IdentityUser | None = None
    guest_session: GuestSessionInfo | None = None

    @property
    def is_authenticated(self) -> bool:
        return self.user is not None

    @property
    def is_guest(self) -> bool:
        return self.user is None and self.guest_session is not None

    @property
    def is_anonymous(self) -> bool:
        return self.user is None and self.guest_session is None

    @property
    def subject_ids(self) -> tuple[UUID | None, UUID | None]:
        return (
            self.user.id if self.user is not None else None,
            self.guest_session.id if self.guest_session is not None else None,
        )
