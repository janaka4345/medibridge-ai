"""Catalog module tables with PostGIS geography, pg_trgm, and audit revisions.

Revision ID: 0003_catalog_tables
Revises: 0002_identity_tables
Create Date: 2026-12-04 01:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.modules.catalog.infrastructure.orm import GeographyPoint

revision: str = "0003_catalog_tables"
down_revision: str | Sequence[str] | None = "0002_identity_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "specialties",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_specialties_code", "specialties", ["code"], unique=True)

    op.create_table(
        "specialty_aliases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("specialty_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("alias", sa.String(length=160), nullable=False),
        sa.Column("normalized_alias", sa.String(length=160), nullable=False),
        sa.Column("source_hint", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["specialty_id"], ["specialties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_alias"),
    )
    op.create_index("ix_specialty_aliases_specialty_id", "specialty_aliases", ["specialty_id"])
    op.create_index(
        "ix_specialty_aliases_normalized_alias",
        "specialty_aliases",
        ["normalized_alias"],
        unique=True,
    )

    op.create_table(
        "hospitals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name_i18n", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("branch_name", sa.String(length=160), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("district", sa.String(length=100), nullable=True),
        sa.Column("province", sa.String(length=100), nullable=True),
        sa.Column("location", GeographyPoint(), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("website_url", sa.Text(), nullable=True),
        sa.Column("default_booking_url", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_hospitals_location_gist",
        "hospitals",
        ["location"],
        postgresql_using="gist",
    )
    op.create_index("ix_hospitals_district", "hospitals", ["district"])
    op.create_index("ix_hospitals_city", "hospitals", ["city"])

    op.create_table(
        "doctors",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("canonical_name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=64), nullable=True),
        sa.Column("qualifications_text", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("slmc_number", sa.String(length=64), nullable=True),
        sa.Column("slmc_register_type", sa.String(length=32), nullable=True),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            server_default="unverified_sourced",
            nullable=False,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verification_method", sa.String(length=64), nullable=True),
        sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "publication_status",
            sa.String(length=32),
            server_default="active",
            nullable=False,
        ),
        sa.Column("merged_into_doctor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("suppression_tombstone_hash", sa.String(length=128), nullable=True),
        sa.Column("suppressed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "slmc_register_type IS NULL OR slmc_register_type IN ('general', 'specialist')",
            name="ck_doctors_slmc_register_type_valid",
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified_sourced', 'general_verified', "
            "'specialist_verified', 'verification_expired')",
            name="ck_doctors_verification_status_valid",
        ),
        sa.CheckConstraint(
            "verification_method IS NULL OR verification_method IN ("
            "'manual_slmc_lookup', 'hospital_attestation', 'slmc_data_feed')",
            name="ck_doctors_verification_method_valid",
        ),
        sa.CheckConstraint(
            "publication_status IN ('active', 'hidden', 'suppressed_opt_out')",
            name="ck_doctors_publication_status_valid",
        ),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["merged_into_doctor_id"], ["doctors.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slmc_number"),
        sa.UniqueConstraint("suppression_tombstone_hash"),
    )
    op.create_index(
        "ix_doctors_normalized_name_trgm",
        "doctors",
        ["normalized_name"],
        postgresql_using="gin",
        postgresql_ops={"normalized_name": "gin_trgm_ops"},
    )
    op.create_index("ix_doctors_publication_status", "doctors", ["publication_status"])
    op.create_index("ix_doctors_verification_status", "doctors", ["verification_status"])
    op.create_index("ix_doctors_merged_into_doctor_id", "doctors", ["merged_into_doctor_id"])

    op.create_table(
        "doctor_specialties",
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("specialty_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["specialty_id"], ["specialties.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("doctor_id", "specialty_id"),
    )
    op.create_index("ix_doctor_specialties_specialty_id", "doctor_specialties", ["specialty_id"])

    op.create_table(
        "doctor_hospitals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_url", sa.Text(), nullable=True),
        sa.Column("consultation_notes", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_label", sa.String(length=120), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column(
            "last_observed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("doctor_id", "hospital_id", name="uq_doctor_hospitals_doctor_hospital"),
    )
    op.create_index("ix_doctor_hospitals_doctor_id", "doctor_hospitals", ["doctor_id"])
    op.create_index("ix_doctor_hospitals_hospital_id", "doctor_hospitals", ["hospital_id"])

    op.create_table(
        "published_schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_hospital_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("day_of_week", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("fee_min_lkr", sa.Integer(), nullable=True),
        sa.Column("fee_max_lkr", sa.Integer(), nullable=True),
        sa.Column("booking_url", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column(
            "last_observed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_published_schedules_day_of_week_valid",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_hospital_id"], ["doctor_hospitals.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_published_schedules_doctor_hospital_id",
        "published_schedules",
        ["doctor_hospital_id"],
    )
    op.create_index(
        "ix_published_schedules_last_observed_at",
        "published_schedules",
        ["last_observed_at"],
    )

    op.create_table(
        "doctor_source_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_key", sa.String(length=255), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id", "external_source_key", name="uq_doctor_source_links_source_key"
        ),
    )
    op.create_index("ix_doctor_source_links_doctor_id", "doctor_source_links", ["doctor_id"])

    op.create_table(
        "catalog_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("before_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entity_type IN ('specialty', 'specialty_alias', 'hospital', "
            "'doctor', 'doctor_hospital', 'published_schedule')",
            name="ck_catalog_revisions_entity_type_valid",
        ),
        sa.CheckConstraint(
            "action IN ('create', 'update', 'verify', 'merge', 'suppress_opt_out', 'deactivate')",
            name="ck_catalog_revisions_action_valid",
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_catalog_revisions_entity", "catalog_revisions", ["entity_type", "entity_id"]
    )
    op.create_index("ix_catalog_revisions_actor_user_id", "catalog_revisions", ["actor_user_id"])


def downgrade() -> None:
    op.drop_index("ix_catalog_revisions_actor_user_id", table_name="catalog_revisions")
    op.drop_index("ix_catalog_revisions_entity", table_name="catalog_revisions")
    op.drop_table("catalog_revisions")

    op.drop_index("ix_doctor_source_links_doctor_id", table_name="doctor_source_links")
    op.drop_table("doctor_source_links")

    op.drop_index("ix_published_schedules_last_observed_at", table_name="published_schedules")
    op.drop_index("ix_published_schedules_doctor_hospital_id", table_name="published_schedules")
    op.drop_table("published_schedules")

    op.drop_index("ix_doctor_hospitals_hospital_id", table_name="doctor_hospitals")
    op.drop_index("ix_doctor_hospitals_doctor_id", table_name="doctor_hospitals")
    op.drop_table("doctor_hospitals")

    op.drop_index("ix_doctor_specialties_specialty_id", table_name="doctor_specialties")
    op.drop_table("doctor_specialties")

    op.drop_index("ix_doctors_merged_into_doctor_id", table_name="doctors")
    op.drop_index("ix_doctors_verification_status", table_name="doctors")
    op.drop_index("ix_doctors_publication_status", table_name="doctors")
    op.drop_index("ix_doctors_normalized_name_trgm", table_name="doctors")
    op.drop_table("doctors")

    op.drop_index("ix_hospitals_city", table_name="hospitals")
    op.drop_index("ix_hospitals_district", table_name="hospitals")
    op.drop_index("ix_hospitals_location_gist", table_name="hospitals")
    op.drop_table("hospitals")

    op.drop_index("ix_specialty_aliases_normalized_alias", table_name="specialty_aliases")
    op.drop_index("ix_specialty_aliases_specialty_id", table_name="specialty_aliases")
    op.drop_table("specialty_aliases")

    op.drop_index("ix_specialties_code", table_name="specialties")
    op.drop_table("specialties")
