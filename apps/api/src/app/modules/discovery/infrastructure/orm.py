"""SQLAlchemy ORM models for discovery_threads, discovery_turns, and saved_doctors (ADR-0005)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.discovery.domain.xml_isolation import generate_uuid7
from app.shared.db.base import Base


class DiscoveryThreadORM(Base):
    __tablename__ = "discovery_threads"
    __table_args__ = (
        CheckConstraint(
            "(user_id IS NOT NULL AND guest_session_id IS NULL) OR "
            "(user_id IS NULL AND guest_session_id IS NOT NULL)",
            name="ck_discovery_threads_exactly_one_owner",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=generate_uuid7)
    user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    guest_session_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("guest_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DiscoveryTurnORM(Base):
    __tablename__ = "discovery_turns"
    __table_args__ = (
        UniqueConstraint("thread_id", "turn_index", name="uq_discovery_turns_thread_turn_index"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=generate_uuid7)
    thread_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("discovery_threads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    user_message: Mapped[str] = mapped_column(Text, nullable=False)
    safety_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    intake_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    specialties_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    shortlist_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    degraded_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    assistant_text: Mapped[str] = mapped_column(Text, nullable=False)
    ruleset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    guardrail_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    guardrail_retried: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SavedDoctorORM(Base):
    __tablename__ = "saved_doctors"
    __table_args__ = (
        UniqueConstraint("user_id", "doctor_id", name="uq_saved_doctors_user_doctor"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=generate_uuid7)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    doctor_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
