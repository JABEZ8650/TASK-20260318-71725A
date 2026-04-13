"""add organization invites

Revision ID: 20260413_0001
Revises: 20260413_0000
Create Date: 2026-04-13 23:54:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260413_0001"
down_revision = "20260413_0000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organization_invites",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("invited_email_lookup_hash", sa.String(), nullable=False),
        sa.Column("token", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("used_by_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["used_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index(op.f("ix_organization_invites_id"), "organization_invites", ["id"], unique=False)
    op.create_index(op.f("ix_organization_invites_organization_id"), "organization_invites", ["organization_id"], unique=False)
    op.create_index(
        op.f("ix_organization_invites_invited_email_lookup_hash"),
        "organization_invites",
        ["invited_email_lookup_hash"],
        unique=False,
    )
    op.create_index(op.f("ix_organization_invites_token"), "organization_invites", ["token"], unique=True)
    op.create_index(op.f("ix_organization_invites_expires_at"), "organization_invites", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_organization_invites_expires_at"), table_name="organization_invites")
    op.drop_index(op.f("ix_organization_invites_token"), table_name="organization_invites")
    op.drop_index(op.f("ix_organization_invites_invited_email_lookup_hash"), table_name="organization_invites")
    op.drop_index(op.f("ix_organization_invites_organization_id"), table_name="organization_invites")
    op.drop_index(op.f("ix_organization_invites_id"), table_name="organization_invites")
    op.drop_table("organization_invites")
