"""add organizations.created_by_id

Revision ID: 20260414_0003
Revises: 20260414_0002
Create Date: 2026-04-14 12:00:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260414_0003"
down_revision = "20260414_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("created_by_id", postgresql.UUID(as_uuid=False), nullable=True),
    )
    op.create_foreign_key(
        "fk_organizations_created_by_id_users",
        "organizations",
        "users",
        ["created_by_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_organizations_created_by_id"),
        "organizations",
        ["created_by_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_organizations_created_by_id"), table_name="organizations")
    op.drop_constraint("fk_organizations_created_by_id_users", "organizations", type_="foreignkey")
    op.drop_column("organizations", "created_by_id")
