from datetime import datetime, time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from app.shared.db.base import Base


class GeographyPoint(UserDefinedType[Any]):
    """SQLAlchemy type for PostGIS GEOGRAPHY(Point, 4326) columns."""

    cache_ok = True

    def get_col_spec(self, **_kw: Any) -> str:
        return "geography(Point, 4326)"


class SpecialtyORM(Base):
    __tablename__ = "specialties"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name_i18n: Mapped[dict[str, str | None]] = mapped_column(JSONB, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class SpecialtyAliasORM(Base):
    __tablename__ = "specialty_aliases"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    specialty_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("specialties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alias: Mapped[str] = mapped_column(String(160), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(
        String(160), unique=True, nullable=False, index=True
    )
    source_hint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class HospitalORM(Base):
    __tablename__ = "hospitals"
    __table_args__ = (
        Index("ix_hospitals_location_gist", "location", postgresql_using="gist"),
        Index("ix_hospitals_district", "district"),
        Index("ix_hospitals_city", "city"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name_i18n: Mapped[dict[str, str | None]] = mapped_column(JSONB, nullable=False)
    branch_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    province: Mapped[str | None] = mapped_column(String(100), nullable=True)
    location: Mapped[Any | None] = mapped_column(GeographyPoint(), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    website_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_booking_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DoctorORM(Base):
    __tablename__ = "doctors"
    __table_args__ = (
        CheckConstraint(
            "slmc_register_type IS NULL OR slmc_register_type IN ('general', 'specialist')",
            name="ck_doctors_slmc_register_type_valid",
        ),
        CheckConstraint(
            "verification_status IN ('unverified_sourced', 'general_verified', "
            "'specialist_verified', 'verification_expired')",
            name="ck_doctors_verification_status_valid",
        ),
        CheckConstraint(
            "verification_method IS NULL OR verification_method IN ("
            "'manual_slmc_lookup', 'hospital_attestation', 'slmc_data_feed')",
            name="ck_doctors_verification_method_valid",
        ),
        CheckConstraint(
            "publication_status IN ('active', 'hidden', 'suppressed_opt_out')",
            name="ck_doctors_publication_status_valid",
        ),
        Index(
            "ix_doctors_normalized_name_trgm",
            "normalized_name",
            postgresql_using="gin",
            postgresql_ops={"normalized_name": "gin_trgm_ops"},
        ),
        Index("ix_doctors_publication_status", "publication_status"),
        Index("ix_doctors_verification_status", "verification_status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str | None] = mapped_column(String(64), nullable=True)
    qualifications_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    slmc_number: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    slmc_register_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unverified_sourced",
        server_default="unverified_sourced",
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    verification_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    publication_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        server_default="active",
    )
    merged_into_doctor_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    suppression_tombstone_hash: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )
    suppressed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DoctorSpecialtyORM(Base):
    __tablename__ = "doctor_specialties"
    __table_args__ = (Index("ix_doctor_specialties_specialty_id", "specialty_id"),)

    doctor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="CASCADE"),
        primary_key=True,
    )
    specialty_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("specialties.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class DoctorHospitalORM(Base):
    __tablename__ = "doctor_hospitals"
    __table_args__ = (
        UniqueConstraint("doctor_id", "hospital_id", name="uq_doctor_hospitals_doctor_hospital"),
        Index("ix_doctor_hospitals_doctor_id", "doctor_id"),
        Index("ix_doctor_hospitals_hospital_id", "hospital_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    doctor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="CASCADE"),
        nullable=False,
    )
    hospital_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("hospitals.id", ondelete="CASCADE"),
        nullable=False,
    )
    booking_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    consultation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    source_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class PublishedScheduleORM(Base):
    __tablename__ = "published_schedules"
    __table_args__ = (
        CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_published_schedules_day_of_week_valid",
        ),
        Index("ix_published_schedules_doctor_hospital_id", "doctor_hospital_id"),
        Index("ix_published_schedules_last_observed_at", "last_observed_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    doctor_hospital_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("doctor_hospitals.id", ondelete="CASCADE"),
        nullable=False,
    )
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    fee_min_lkr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fee_max_lkr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    booking_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DoctorSourceLinkORM(Base):
    __tablename__ = "doctor_source_links"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "external_source_key", name="uq_doctor_source_links_source_key"
        ),
        Index("ix_doctor_source_links_doctor_id", "doctor_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    external_source_key: Mapped[str] = mapped_column(String(255), nullable=False)
    doctor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class CatalogRevisionORM(Base):
    __tablename__ = "catalog_revisions"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('specialty', 'specialty_alias', 'hospital', "
            "'doctor', 'doctor_hospital', 'published_schedule')",
            name="ck_catalog_revisions_entity_type_valid",
        ),
        CheckConstraint(
            "action IN ('create', 'update', 'verify', 'merge', 'suppress_opt_out', 'deactivate')",
            name="ck_catalog_revisions_action_valid",
        ),
        Index("ix_catalog_revisions_entity", "entity_type", "entity_id"),
        Index("ix_catalog_revisions_actor_user_id", "actor_user_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    before_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
