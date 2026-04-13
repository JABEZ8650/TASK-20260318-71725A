"""explicit baseline schema

Revision ID: 20260413_0000
Revises:
Create Date: 2026-04-13 00:00:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260413_0000"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("organization_code", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("organization_code"),
    )
    op.create_index(op.f("ix_organizations_id"), "organizations", ["id"], unique=False)
    op.create_index(op.f("ix_organizations_name"), "organizations", ["name"], unique=True)
    op.create_index(op.f("ix_organizations_organization_code"), "organizations", ["organization_code"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_permissions_id"), "permissions", ["id"], unique=False)
    op.create_index(op.f("ix_permissions_name"), "permissions", ["name"], unique=True)

    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_roles_id"), "roles", ["id"], unique=False)
    op.create_index(op.f("ix_roles_organization_id"), "roles", ["organization_id"], unique=False)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("username_lookup_hash", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("email_lookup_hash", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=True),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email_lookup_hash"),
    )
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)
    op.create_index(op.f("ix_users_organization_id"), "users", ["organization_id"], unique=False)
    op.create_index(op.f("ix_users_email_lookup_hash"), "users", ["email_lookup_hash"], unique=True)
    op.create_index(op.f("ix_users_username_lookup_hash"), "users", ["username_lookup_hash"], unique=True)

    op.create_table(
        "role_permissions",
        sa.Column("role_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
    )

    op.create_table(
        "user_roles",
        sa.Column("user_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )
    op.create_index(op.f("ix_user_roles_organization_id"), "user_roles", ["organization_id"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("action_type", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_logs_id"), "audit_logs", ["id"], unique=False)
    op.create_index(op.f("ix_audit_logs_action_type"), "audit_logs", ["action_type"], unique=False)
    op.create_index(op.f("ix_audit_logs_organization_id"), "audit_logs", ["organization_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_timestamp"), "audit_logs", ["timestamp"], unique=False)

    op.create_table(
        "failed_login_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_failed_login_attempts_id"), "failed_login_attempts", ["id"], unique=False)
    op.create_index(op.f("ix_failed_login_attempts_user_id"), "failed_login_attempts", ["user_id"], unique=False)
    op.create_index(op.f("ix_failed_login_attempts_timestamp"), "failed_login_attempts", ["timestamp"], unique=False)

    op.create_table(
        "workflow_templates",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_workflow_templates_id"), "workflow_templates", ["id"], unique=False)
    op.create_index(op.f("ix_workflow_templates_name"), "workflow_templates", ["name"], unique=False)
    op.create_index(op.f("ix_workflow_templates_organization_id"), "workflow_templates", ["organization_id"], unique=False)

    op.create_table(
        "workflow_template_versions",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("template_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["template_id"], ["workflow_templates.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_workflow_template_versions_id"), "workflow_template_versions", ["id"], unique=False)
    op.create_index(op.f("ix_workflow_template_versions_template_id"), "workflow_template_versions", ["template_id"], unique=False)
    op.create_index(op.f("ix_workflow_template_versions_organization_id"), "workflow_template_versions", ["organization_id"], unique=False)

    op.create_table(
        "workflow_instances",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("template_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("creator_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("business_number", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("current_node_id", sa.String(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["creator_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["template_id"], ["workflow_templates.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_workflow_instances_id"), "workflow_instances", ["id"], unique=False)
    op.create_index(op.f("ix_workflow_instances_template_id"), "workflow_instances", ["template_id"], unique=False)
    op.create_index(op.f("ix_workflow_instances_organization_id"), "workflow_instances", ["organization_id"], unique=False)
    op.create_index(op.f("ix_workflow_instances_business_number"), "workflow_instances", ["business_number"], unique=False)

    op.create_table(
        "workflow_idempotency_keys",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("idempotency_key", sa.String(), nullable=False),
        sa.Column("workflow_instance_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["workflow_instance_id"], ["workflow_instances.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_workflow_idempotency_org_key"),
    )
    op.create_index(op.f("ix_workflow_idempotency_keys_id"), "workflow_idempotency_keys", ["id"], unique=False)
    op.create_index(op.f("ix_workflow_idempotency_keys_organization_id"), "workflow_idempotency_keys", ["organization_id"], unique=False)
    op.create_index(op.f("ix_workflow_idempotency_keys_idempotency_key"), "workflow_idempotency_keys", ["idempotency_key"], unique=False)
    op.create_index(op.f("ix_workflow_idempotency_keys_workflow_instance_id"), "workflow_idempotency_keys", ["workflow_instance_id"], unique=False)
    op.create_index(op.f("ix_workflow_idempotency_keys_expires_at"), "workflow_idempotency_keys", ["expires_at"], unique=False)

    op.create_table(
        "workflow_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("instance_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("assigned_role_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("node_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminder_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.ForeignKeyConstraint(["assigned_role_id"], ["roles.id"]),
        sa.ForeignKeyConstraint(["completed_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["instance_id"], ["workflow_instances.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_workflow_tasks_id"), "workflow_tasks", ["id"], unique=False)
    op.create_index(op.f("ix_workflow_tasks_instance_id"), "workflow_tasks", ["instance_id"], unique=False)
    op.create_index(op.f("ix_workflow_tasks_organization_id"), "workflow_tasks", ["organization_id"], unique=False)

    op.create_table(
        "attachments",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("filename", sa.String(), nullable=False),
        sa.Column("content_type", sa.String(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_hash", sa.String(), nullable=False),
        sa.Column("storage_path", sa.String(), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("uploader_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("business_type", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["uploader_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_attachments_id"), "attachments", ["id"], unique=False)
    op.create_index(op.f("ix_attachments_file_hash"), "attachments", ["file_hash"], unique=False)
    op.create_index(op.f("ix_attachments_organization_id"), "attachments", ["organization_id"], unique=False)
    op.create_index(op.f("ix_attachments_business_type"), "attachments", ["business_type"], unique=False)
    op.create_index(op.f("ix_attachments_business_id"), "attachments", ["business_id"], unique=False)
    op.create_index(op.f("ix_attachments_timestamp"), "attachments", ["timestamp"], unique=False)

    op.create_table(
        "export_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("creator_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("file_path", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["creator_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_export_jobs_id"), "export_jobs", ["id"], unique=False)
    op.create_index(op.f("ix_export_jobs_organization_id"), "export_jobs", ["organization_id"], unique=False)

    op.create_table(
        "batch_imports",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("uploader_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("total_records", sa.Integer(), nullable=False),
        sa.Column("successful_records", sa.Integer(), nullable=False),
        sa.Column("failed_records", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["uploader_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_batch_imports_id"), "batch_imports", ["id"], unique=False)
    op.create_index(op.f("ix_batch_imports_organization_id"), "batch_imports", ["organization_id"], unique=False)

    op.create_table(
        "batch_import_errors",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("record_index", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.String(), nullable=False),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["batch_id"], ["batch_imports.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_batch_import_errors_id"), "batch_import_errors", ["id"], unique=False)
    op.create_index(op.f("ix_batch_import_errors_batch_id"), "batch_import_errors", ["batch_id"], unique=False)

    op.create_table(
        "backup_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("backup_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("file_path", sa.String(), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "backup_date", name="uq_backup_snapshot_org_date"),
    )
    op.create_index(op.f("ix_backup_snapshots_id"), "backup_snapshots", ["id"], unique=False)
    op.create_index(op.f("ix_backup_snapshots_organization_id"), "backup_snapshots", ["organization_id"], unique=False)
    op.create_index(op.f("ix_backup_snapshots_backup_date"), "backup_snapshots", ["backup_date"], unique=False)

    op.create_table(
        "data_dictionary_entries",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("entity_name", sa.String(), nullable=False),
        sa.Column("field_name", sa.String(), nullable=False),
        sa.Column("field_type", sa.String(), nullable=False),
        sa.Column("classification", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "entity_name", "field_name", name="uq_data_dictionary_org_entity_field"),
    )
    op.create_index(op.f("ix_data_dictionary_entries_id"), "data_dictionary_entries", ["id"], unique=False)
    op.create_index(op.f("ix_data_dictionary_entries_organization_id"), "data_dictionary_entries", ["organization_id"], unique=False)
    op.create_index(op.f("ix_data_dictionary_entries_entity_name"), "data_dictionary_entries", ["entity_name"], unique=False)
    op.create_index(op.f("ix_data_dictionary_entries_field_name"), "data_dictionary_entries", ["field_name"], unique=False)

    op.create_table(
        "metric_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("metric_name", sa.String(), nullable=False),
        sa.Column("metric_value", sa.Integer(), nullable=False),
        sa.Column("dimensions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("captured_by_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.ForeignKeyConstraint(["captured_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "metric_name", "snapshot_date", name="uq_metric_snapshot_org_metric_date"),
    )
    op.create_index(op.f("ix_metric_snapshots_id"), "metric_snapshots", ["id"], unique=False)
    op.create_index(op.f("ix_metric_snapshots_organization_id"), "metric_snapshots", ["organization_id"], unique=False)
    op.create_index(op.f("ix_metric_snapshots_metric_name"), "metric_snapshots", ["metric_name"], unique=False)
    op.create_index(op.f("ix_metric_snapshots_snapshot_date"), "metric_snapshots", ["snapshot_date"], unique=False)

    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("jti"),
    )
    op.create_index(op.f("ix_revoked_tokens_jti"), "revoked_tokens", ["jti"], unique=False)
    op.create_index(op.f("ix_revoked_tokens_user_id"), "revoked_tokens", ["user_id"], unique=False)
    op.create_index(op.f("ix_revoked_tokens_organization_id"), "revoked_tokens", ["organization_id"], unique=False)
    op.create_index(op.f("ix_revoked_tokens_expires_at"), "revoked_tokens", ["expires_at"], unique=False)

    op.create_table(
        "password_reset_tokens",
        sa.Column("token", sa.String(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("token"),
    )
    op.create_index(op.f("ix_password_reset_tokens_token"), "password_reset_tokens", ["token"], unique=False)
    op.create_index(op.f("ix_password_reset_tokens_user_id"), "password_reset_tokens", ["user_id"], unique=False)
    op.create_index(op.f("ix_password_reset_tokens_organization_id"), "password_reset_tokens", ["organization_id"], unique=False)
    op.create_index(op.f("ix_password_reset_tokens_expires_at"), "password_reset_tokens", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_password_reset_tokens_expires_at"), table_name="password_reset_tokens")
    op.drop_index(op.f("ix_password_reset_tokens_organization_id"), table_name="password_reset_tokens")
    op.drop_index(op.f("ix_password_reset_tokens_user_id"), table_name="password_reset_tokens")
    op.drop_index(op.f("ix_password_reset_tokens_token"), table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    op.drop_index(op.f("ix_revoked_tokens_expires_at"), table_name="revoked_tokens")
    op.drop_index(op.f("ix_revoked_tokens_organization_id"), table_name="revoked_tokens")
    op.drop_index(op.f("ix_revoked_tokens_user_id"), table_name="revoked_tokens")
    op.drop_index(op.f("ix_revoked_tokens_jti"), table_name="revoked_tokens")
    op.drop_table("revoked_tokens")

    op.drop_index(op.f("ix_metric_snapshots_snapshot_date"), table_name="metric_snapshots")
    op.drop_index(op.f("ix_metric_snapshots_metric_name"), table_name="metric_snapshots")
    op.drop_index(op.f("ix_metric_snapshots_organization_id"), table_name="metric_snapshots")
    op.drop_index(op.f("ix_metric_snapshots_id"), table_name="metric_snapshots")
    op.drop_table("metric_snapshots")

    op.drop_index(op.f("ix_data_dictionary_entries_field_name"), table_name="data_dictionary_entries")
    op.drop_index(op.f("ix_data_dictionary_entries_entity_name"), table_name="data_dictionary_entries")
    op.drop_index(op.f("ix_data_dictionary_entries_organization_id"), table_name="data_dictionary_entries")
    op.drop_index(op.f("ix_data_dictionary_entries_id"), table_name="data_dictionary_entries")
    op.drop_table("data_dictionary_entries")

    op.drop_index(op.f("ix_backup_snapshots_backup_date"), table_name="backup_snapshots")
    op.drop_index(op.f("ix_backup_snapshots_organization_id"), table_name="backup_snapshots")
    op.drop_index(op.f("ix_backup_snapshots_id"), table_name="backup_snapshots")
    op.drop_table("backup_snapshots")

    op.drop_index(op.f("ix_batch_import_errors_batch_id"), table_name="batch_import_errors")
    op.drop_index(op.f("ix_batch_import_errors_id"), table_name="batch_import_errors")
    op.drop_table("batch_import_errors")

    op.drop_index(op.f("ix_batch_imports_organization_id"), table_name="batch_imports")
    op.drop_index(op.f("ix_batch_imports_id"), table_name="batch_imports")
    op.drop_table("batch_imports")

    op.drop_index(op.f("ix_export_jobs_organization_id"), table_name="export_jobs")
    op.drop_index(op.f("ix_export_jobs_id"), table_name="export_jobs")
    op.drop_table("export_jobs")

    op.drop_index(op.f("ix_attachments_timestamp"), table_name="attachments")
    op.drop_index(op.f("ix_attachments_business_id"), table_name="attachments")
    op.drop_index(op.f("ix_attachments_business_type"), table_name="attachments")
    op.drop_index(op.f("ix_attachments_organization_id"), table_name="attachments")
    op.drop_index(op.f("ix_attachments_file_hash"), table_name="attachments")
    op.drop_index(op.f("ix_attachments_id"), table_name="attachments")
    op.drop_table("attachments")

    op.drop_index(op.f("ix_workflow_tasks_organization_id"), table_name="workflow_tasks")
    op.drop_index(op.f("ix_workflow_tasks_instance_id"), table_name="workflow_tasks")
    op.drop_index(op.f("ix_workflow_tasks_id"), table_name="workflow_tasks")
    op.drop_table("workflow_tasks")

    op.drop_index(op.f("ix_workflow_idempotency_keys_expires_at"), table_name="workflow_idempotency_keys")
    op.drop_index(op.f("ix_workflow_idempotency_keys_workflow_instance_id"), table_name="workflow_idempotency_keys")
    op.drop_index(op.f("ix_workflow_idempotency_keys_idempotency_key"), table_name="workflow_idempotency_keys")
    op.drop_index(op.f("ix_workflow_idempotency_keys_organization_id"), table_name="workflow_idempotency_keys")
    op.drop_index(op.f("ix_workflow_idempotency_keys_id"), table_name="workflow_idempotency_keys")
    op.drop_table("workflow_idempotency_keys")

    op.drop_index(op.f("ix_workflow_instances_business_number"), table_name="workflow_instances")
    op.drop_index(op.f("ix_workflow_instances_organization_id"), table_name="workflow_instances")
    op.drop_index(op.f("ix_workflow_instances_template_id"), table_name="workflow_instances")
    op.drop_index(op.f("ix_workflow_instances_id"), table_name="workflow_instances")
    op.drop_table("workflow_instances")

    op.drop_index(op.f("ix_workflow_template_versions_organization_id"), table_name="workflow_template_versions")
    op.drop_index(op.f("ix_workflow_template_versions_template_id"), table_name="workflow_template_versions")
    op.drop_index(op.f("ix_workflow_template_versions_id"), table_name="workflow_template_versions")
    op.drop_table("workflow_template_versions")

    op.drop_index(op.f("ix_workflow_templates_organization_id"), table_name="workflow_templates")
    op.drop_index(op.f("ix_workflow_templates_name"), table_name="workflow_templates")
    op.drop_index(op.f("ix_workflow_templates_id"), table_name="workflow_templates")
    op.drop_table("workflow_templates")

    op.drop_index(op.f("ix_failed_login_attempts_timestamp"), table_name="failed_login_attempts")
    op.drop_index(op.f("ix_failed_login_attempts_user_id"), table_name="failed_login_attempts")
    op.drop_index(op.f("ix_failed_login_attempts_id"), table_name="failed_login_attempts")
    op.drop_table("failed_login_attempts")

    op.drop_index(op.f("ix_audit_logs_timestamp"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_organization_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_action_type"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_id"), table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index(op.f("ix_user_roles_organization_id"), table_name="user_roles")
    op.drop_table("user_roles")

    op.drop_table("role_permissions")

    op.drop_index(op.f("ix_users_username_lookup_hash"), table_name="users")
    op.drop_index(op.f("ix_users_email_lookup_hash"), table_name="users")
    op.drop_index(op.f("ix_users_organization_id"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_table("users")

    op.drop_index(op.f("ix_roles_organization_id"), table_name="roles")
    op.drop_index(op.f("ix_roles_id"), table_name="roles")
    op.drop_table("roles")

    op.drop_index(op.f("ix_permissions_name"), table_name="permissions")
    op.drop_index(op.f("ix_permissions_id"), table_name="permissions")
    op.drop_table("permissions")

    op.drop_index(op.f("ix_organizations_organization_code"), table_name="organizations")
    op.drop_index(op.f("ix_organizations_name"), table_name="organizations")
    op.drop_index(op.f("ix_organizations_id"), table_name="organizations")
    op.drop_table("organizations")
