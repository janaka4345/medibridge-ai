"""Discovery module thread ownership table for unified AsyncPostgresSaver checkpointing.

Revision ID: 0005_discovery_threads
Revises: 0004_safety_clinical_rulesets
Create Date: 2026-12-06 11:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_discovery_threads"
down_revision: str | Sequence[str] | None = "0004_safety_clinical_rulesets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "discovery_threads",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("guest_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_discovery_threads"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_discovery_threads_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["guest_session_id"],
            ["guest_sessions.id"],
            name="fk_discovery_threads_guest_session_id",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "(user_id IS NOT NULL AND guest_session_id IS NULL) OR "
            "(user_id IS NULL AND guest_session_id IS NOT NULL)",
            name="ck_discovery_threads_exactly_one_owner",
        ),
    )
    op.create_index("ix_discovery_threads_user_id", "discovery_threads", ["user_id"])
    op.create_index(
        "ix_discovery_threads_guest_session_id",
        "discovery_threads",
        ["guest_session_id"],
    )
    op.create_index("ix_discovery_threads_expires_at", "discovery_threads", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_discovery_threads_expires_at", table_name="discovery_threads")
    op.drop_index("ix_discovery_threads_guest_session_id", table_name="discovery_threads")
    op.drop_index("ix_discovery_threads_user_id", table_name="discovery_threads")
    op.drop_table("discovery_threads")
