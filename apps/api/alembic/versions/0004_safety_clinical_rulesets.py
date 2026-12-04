"""Safety module tables: clinical_rulesets and append-only clinical_ruleset_audit_logs.

Revision ID: 0004_safety_clinical_rulesets
Revises: 0003_catalog_tables
Create Date: 2026-12-04 17:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_safety_clinical_rulesets"
down_revision: str | Sequence[str] | None = "0003_catalog_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clinical_rulesets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("change_summary", sa.Text(), nullable=True),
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
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_clinical_rulesets"),
        sa.UniqueConstraint("version", name="uq_clinical_rulesets_version"),
        sa.CheckConstraint(
            "status IN ('draft', 'in_review', 'approved', 'active', 'archived')",
            name="ck_clinical_rulesets_status",
        ),
        sa.CheckConstraint(
            "approved_by IS NULL OR created_by IS NULL OR approved_by <> created_by",
            name="ck_clinical_rulesets_distinct_approver",
        ),
    )
    op.create_index("ix_clinical_rulesets_status", "clinical_rulesets", ["status"])
    op.create_index(
        "uq_clinical_rulesets_single_active",
        "clinical_rulesets",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )

    op.create_table(
        "clinical_ruleset_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ruleset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_label", sa.String(length=128), nullable=True),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_clinical_ruleset_audit_logs"),
        sa.ForeignKeyConstraint(
            ["ruleset_id"],
            ["clinical_rulesets.id"],
            name="fk_clinical_ruleset_audit_logs_ruleset_id",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "action IN ('created_draft', 'submitted_for_review', 'approved', "
            "'activated', 'archived', 'seeded_dev_draft')",
            name="ck_clinical_ruleset_audit_logs_action",
        ),
    )
    op.create_index(
        "ix_clinical_ruleset_audit_logs_ruleset_created",
        "clinical_ruleset_audit_logs",
        ["ruleset_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_clinical_ruleset_audit_logs_ruleset_created",
        table_name="clinical_ruleset_audit_logs",
    )
    op.drop_table("clinical_ruleset_audit_logs")
    op.drop_index("uq_clinical_rulesets_single_active", table_name="clinical_rulesets")
    op.drop_index("ix_clinical_rulesets_status", table_name="clinical_rulesets")
    op.drop_table("clinical_rulesets")
