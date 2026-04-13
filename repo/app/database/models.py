import uuid
from datetime import datetime, timezone, date
from sqlalchemy import Column, String, Boolean, Integer, DateTime, Date, ForeignKey, Table, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database.base import Base
from app.core.security import encrypt_sensitive_value, decrypt_sensitive_value, sensitive_lookup_hash

def generate_uuid():
    return str(uuid.uuid4())

# Association Tables
role_permission_table = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", UUID(as_uuid=False), ForeignKey("roles.id"), primary_key=True),
    Column("permission_id", UUID(as_uuid=False), ForeignKey("permissions.id"), primary_key=True)
)

class UserRole(Base):
    __tablename__ = "user_roles"
    
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), primary_key=True)
    role_id = Column(UUID(as_uuid=False), ForeignKey("roles.id"), primary_key=True)
    
    # Crucial Multi-Tenancy mapping for assignments
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    
    # Let's map back explicitly if needed, but primary joins are usually fine.
    # It is cleaner to map relationships through this association object.

class Permission(Base):
    __tablename__ = "permissions"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    name = Column(String, unique=True, index=True, nullable=False) # e.g. "workflow:approve"
    description = Column(String, nullable=True)

class Role(Base):
    __tablename__ = "roles"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    
    # Relations
    permissions = relationship("Permission", secondary=role_permission_table)

class Organization(Base):
    __tablename__ = "organizations"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    organization_code = Column(String, unique=True, index=True, nullable=False)
    created_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class OrganizationInvite(Base):
    __tablename__ = "organization_invites"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    invited_email_lookup_hash = Column(String, nullable=False, index=True)
    token = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    used_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

class FailedLoginAttempt(Base):
    __tablename__ = "failed_login_attempts"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("organization_id", "username_lookup_hash", name="uq_users_org_username_lookup_hash"),
    )
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    username_ciphertext = Column("username", String, nullable=False)
    username_lookup_hash = Column(String, index=True, nullable=False)
    email_ciphertext = Column("email", String, nullable=False)
    email_lookup_hash = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    
    # Crucial Multi-Tenancy Boundary
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    
    # Login protection
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # In caching relationships using implicit joins through UserRole
    # We want to traverse `user -> user_roles -> roles -> permissions` easily
    roles = relationship("Role", secondary="user_roles")

    @property
    def username(self) -> str:
        return decrypt_sensitive_value(self.username_ciphertext)

    @username.setter
    def username(self, value: str) -> None:
        self.username_ciphertext = encrypt_sensitive_value(value)
        self.username_lookup_hash = sensitive_lookup_hash(value)

    @property
    def email(self) -> str:
        return decrypt_sensitive_value(self.email_ciphertext)

    @email.setter
    def email(self, value: str) -> None:
        self.email_ciphertext = encrypt_sensitive_value(value)
        self.email_lookup_hash = sensitive_lookup_hash(value)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    actor_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=True, index=True)
    action_type = Column(String, nullable=False, index=True)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=True)
    details = Column(JSONB, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

class WorkflowTemplate(Base):
    __tablename__ = "workflow_templates"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    name = Column(String, nullable=False, index=True)
    
    # Governance additions
    version = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    
    # The JSON node graph defining states and transitions
    definition = Column(JSONB, nullable=False) 
    
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class WorkflowTemplateVersion(Base):
    __tablename__ = "workflow_template_versions"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    template_id = Column(UUID(as_uuid=False), ForeignKey("workflow_templates.id"), nullable=False, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    
    version = Column(Integer, nullable=False)
    definition = Column(JSONB, nullable=False)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)

class WorkflowInstance(Base):
    __tablename__ = "workflow_instances"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    template_id = Column(UUID(as_uuid=False), ForeignKey("workflow_templates.id"), nullable=False, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    creator_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    
    business_number = Column(String, nullable=False, index=True) # Business identifier; 24h idempotency enforced via workflow_idempotency_keys
    
    status = Column(String, nullable=False, default="active") # active, completed, rejected, failed
    current_node_id = Column(String, nullable=False)
    
    # State payload mapping variable data (e.g., {"amount": 1000})
    payload = Column(JSONB, default=dict)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class WorkflowIdempotencyKey(Base):
    __tablename__ = "workflow_idempotency_keys"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_workflow_idempotency_org_key"),
    )

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    idempotency_key = Column(String, nullable=False, index=True)
    workflow_instance_id = Column(UUID(as_uuid=False), ForeignKey("workflow_instances.id"), nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class WorkflowTask(Base):
    __tablename__ = "workflow_tasks"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    instance_id = Column(UUID(as_uuid=False), ForeignKey("workflow_instances.id"), nullable=False, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    
    assigned_role_id = Column(UUID(as_uuid=False), ForeignKey("roles.id"), nullable=True)
    node_id = Column(String, nullable=False)
    
    status = Column(String, nullable=False, default="pending") # pending, completed, sla_breached
    
    due_at = Column(DateTime(timezone=True), nullable=True) # The exact timestamp when this breaches SLA
    reminder_due_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)
    completed_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    decision_comment = Column(String, nullable=True)

class Attachment(Base):
    __tablename__ = "attachments"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    filename = Column(String, nullable=False)
    content_type = Column(String, nullable=False)
    size_bytes = Column(Integer, nullable=False)
    
    file_hash = Column(String, nullable=False, index=True) # Uniqueness and strict deduplication boundary
    storage_path = Column(String, nullable=False) # Safely sandboxed physical mount reference
    
    # Traceability & Multi-Tenancy
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    uploader_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    business_type = Column(String, nullable=False, index=True)
    business_id = Column(String, nullable=False, index=True)
    
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

class ExportJob(Base):
    __tablename__ = "export_jobs"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    creator_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    
    entity_type = Column(String, nullable=False) # e.g. "audit_logs"
    status = Column(String, nullable=False, default="pending") # pending, processing, completed, failed
    
    file_path = Column(String, nullable=True) # Where the CSV is physically written
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)


class DataLineage(Base):
    __tablename__ = "data_lineage"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    source_type = Column(String, nullable=False, index=True)
    source_id = Column(String, nullable=False, index=True)
    target_type = Column(String, nullable=False, index=True)
    target_id = Column(String, nullable=False, index=True)
    trace_id = Column(String, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

class BatchImport(Base):
    __tablename__ = "batch_imports"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    uploader_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    
    total_records = Column(Integer, nullable=False, default=0)
    successful_records = Column(Integer, nullable=False, default=0)
    failed_records = Column(Integer, nullable=False, default=0)
    
    status = Column(String, nullable=False, default="processing") # processing, completed, failed
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class BatchImportError(Base):
    __tablename__ = "batch_import_errors"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    batch_id = Column(UUID(as_uuid=False), ForeignKey("batch_imports.id"), nullable=False, index=True)
    
    record_index = Column(Integer, nullable=False) # Which array index natively failed
    error_message = Column(String, nullable=False)
    raw_payload = Column(JSONB, nullable=False) # The structurally corrupt dictionary
    retry_count = Column(Integer, nullable=False, default=0)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class BackupSnapshot(Base):
    __tablename__ = "backup_snapshots"
    __table_args__ = (
        UniqueConstraint("organization_id", "backup_date", name="uq_backup_snapshot_org_date"),
    )

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    created_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    backup_date = Column(Date, nullable=False, index=True, default=date.today)
    status = Column(String, nullable=False, default="completed")
    file_path = Column(String, nullable=False)
    record_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class DataDictionaryEntry(Base):
    __tablename__ = "data_dictionary_entries"
    __table_args__ = (
        UniqueConstraint("organization_id", "entity_name", "field_name", name="uq_data_dictionary_org_entity_field"),
    )

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    entity_name = Column(String, nullable=False, index=True)
    field_name = Column(String, nullable=False, index=True)
    field_type = Column(String, nullable=False)
    classification = Column(String, nullable=False, default="internal")
    description = Column(String, nullable=True)
    created_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"
    __table_args__ = (
        UniqueConstraint("organization_id", "metric_name", "snapshot_date", name="uq_metric_snapshot_org_metric_date"),
    )

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    metric_name = Column(String, nullable=False, index=True)
    metric_value = Column(Integer, nullable=False, default=0)
    dimensions = Column(JSONB, nullable=False, default=dict)
    snapshot_date = Column(Date, nullable=False, index=True, default=date.today)
    captured_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    captured_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti = Column(String, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    revoked_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    token = Column(String, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

# Application-Level Immutability Hooks
from sqlalchemy import event

@event.listens_for(AuditLog, 'before_update')
def receive_before_update(mapper, connection, target):
    raise Exception("CRITICAL COMPLIANCE BREACH: AuditLogs are strictly append-only. Modification is forbidden.")

@event.listens_for(AuditLog, 'before_delete')
def receive_before_delete(mapper, connection, target):
    raise Exception("CRITICAL COMPLIANCE BREACH: AuditLogs are strictly append-only. Deletion is forbidden.")
