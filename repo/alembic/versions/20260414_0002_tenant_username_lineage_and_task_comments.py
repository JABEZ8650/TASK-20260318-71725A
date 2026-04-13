"""tenant username uniqueness, lineage, and task comments

Revision ID: 20260414_0002
Revises: 20260413_0001
Create Date: 2026-04-14 10:10:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260414_0002"
down_revision = "20260413_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("workflow_tasks", sa.Column("decision_comment", sa.String(), nullable=True))

    op.create_table(
        "data_lineage",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("source_type", sa.String(), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("target_type", sa.String(), nullable=False),
        sa.Column("target_id", sa.String(), nullable=False),
        sa.Column("trace_id", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_data_lineage_id"), "data_lineage", ["id"], unique=False)
    op.create_index(op.f("ix_data_lineage_organization_id"), "data_lineage", ["organization_id"], unique=False)
    op.create_index(op.f("ix_data_lineage_source_type"), "data_lineage", ["source_type"], unique=False)
    op.create_index(op.f("ix_data_lineage_source_id"), "data_lineage", ["source_id"], unique=False)
    op.create_index(op.f("ix_data_lineage_target_type"), "data_lineage", ["target_type"], unique=False)
    op.create_index(op.f("ix_data_lineage_target_id"), "data_lineage", ["target_id"], unique=False)
    op.create_index(op.f("ix_data_lineage_trace_id"), "data_lineage", ["trace_id"], unique=False)

    op.execute("DROP INDEX IF EXISTS ix_users_username_lookup_hash")
    op.create_index(op.f("ix_users_username_lookup_hash"), "users", ["username_lookup_hash"], unique=False)
    op.create_unique_constraint(
        "uq_users_org_username_lookup_hash",
        "users",
        ["organization_id", "username_lookup_hash"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_users_org_username_lookup_hash", "users", type_="unique")
    op.drop_index(op.f("ix_users_username_lookup_hash"), table_name="users")
    op.create_index("ix_users_username_lookup_hash", "users", ["username_lookup_hash"], unique=True)

    op.drop_index(op.f("ix_data_lineage_trace_id"), table_name="data_lineage")
    op.drop_index(op.f("ix_data_lineage_target_id"), table_name="data_lineage")
    op.drop_index(op.f("ix_data_lineage_target_type"), table_name="data_lineage")
    op.drop_index(op.f("ix_data_lineage_source_id"), table_name="data_lineage")
    op.drop_index(op.f("ix_data_lineage_source_type"), table_name="data_lineage")
    op.drop_index(op.f("ix_data_lineage_organization_id"), table_name="data_lineage")
    op.drop_index(op.f("ix_data_lineage_id"), table_name="data_lineage")
    op.drop_table("data_lineage")

    op.drop_column("workflow_tasks", "decision_comment")
