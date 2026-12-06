"""Add discovery_turns and saved_doctors tables (Ticket 09, ADR-0005).

Revision ID: 0006_discovery_turns_saved
Revises: 0005_discovery_threads
Create Date: 2026-12-06 15:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_discovery_turns_saved"
down_revision: str | Sequence[str] | None = "0005_discovery_threads"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "discovery_turns",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("turn_index", sa.Integer(), nullable=False),
        sa.Column("entry_mode", sa.String(length=32), nullable=False),
        sa.Column("user_message", sa.Text(), nullable=False),
        sa.Column("safety_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("intake_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("specialties_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("shortlist_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("degraded_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("assistant_text", sa.Text(), nullable=False),
        sa.Column("ruleset_version", sa.String(length=64), nullable=True),
        sa.Column("guardrail_passed", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("guardrail_retried", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_discovery_turns"),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["discovery_threads.id"],
            name="fk_discovery_turns_thread_id",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("thread_id", "turn_index", name="uq_discovery_turns_thread_turn_index"),
    )
    op.create_index("ix_discovery_turns_thread_id", "discovery_turns", ["thread_id"])

    op.create_table(
        "saved_doctors",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_saved_doctors"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_saved_doctors_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctors.id"],
            name="fk_saved_doctors_doctor_id",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("user_id", "doctor_id", name="uq_saved_doctors_user_doctor"),
    )
    op.create_index("ix_saved_doctors_user_id", "saved_doctors", ["user_id"])
    op.create_index("ix_saved_doctors_doctor_id", "saved_doctors", ["doctor_id"])


def downgrade() -> None:
    op.drop_index("ix_saved_doctors_doctor_id", table_name="saved_doctors")
    op.drop_index("ix_saved_doctors_user_id", table_name="saved_doctors")
    op.drop_table("saved_doctors")
    op.drop_index("ix_discovery_turns_thread_id", table_name="discovery_turns")
    op.drop_table("discovery_turns")
