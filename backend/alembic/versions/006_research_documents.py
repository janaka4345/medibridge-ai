"""research documents registry

Revision ID: 006
Revises: 005
Create Date: 2026-08-01
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "006"
down_revision: Union[str, Sequence[str], None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "research_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("object_key", sa.String(length=1024), nullable=False),
        sa.Column("content_type", sa.String(length=255), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["research_projects.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["research_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("object_key", name="uq_research_documents_object_key"),
    )
    op.create_index(
        op.f("ix_research_documents_project_id"),
        "research_documents",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_research_documents_run_id"),
        "research_documents",
        ["run_id"],
        unique=False,
    )
    op.create_index(
        "uq_research_documents_one_final_per_run",
        "research_documents",
        ["run_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'final_report'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_research_documents_one_final_per_run",
        table_name="research_documents",
    )
    op.drop_index(op.f("ix_research_documents_run_id"), table_name="research_documents")
    op.drop_index(
        op.f("ix_research_documents_project_id"), table_name="research_documents"
    )
    op.drop_table("research_documents")
