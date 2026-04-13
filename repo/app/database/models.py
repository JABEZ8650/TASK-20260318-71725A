import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, Integer, DateTime, ForeignKey, Table
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database.base import Base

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
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class FailedLoginAttempt(Base):
    __tablename__ = "failed_login_attempts"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

class User(Base):
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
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
    
    business_number = Column(String, nullable=False, index=True) # Uniqueness mapped idempotency constraint
    
    status = Column(String, nullable=False, default="active") # active, completed, rejected, failed
    current_node_id = Column(String, nullable=False)
    
    # State payload mapping variable data (e.g., {"amount": 1000})
    payload = Column(JSONB, default=dict)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class WorkflowTask(Base):
    __tablename__ = "workflow_tasks"
    
    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid, index=True)
    instance_id = Column(UUID(as_uuid=False), ForeignKey("workflow_instances.id"), nullable=False, index=True)
    organization_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False, index=True)
    
    assigned_role_id = Column(UUID(as_uuid=False), ForeignKey("roles.id"), nullable=True)
    node_id = Column(String, nullable=False)
    
    status = Column(String, nullable=False, default="pending") # pending, completed, sla_breached
    
    due_at = Column(DateTime(timezone=True), nullable=True) # The exact timestamp when this breaches SLA
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)
    completed_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)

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
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

# Application-Level Immutability Hooks
from sqlalchemy import event

@event.listens_for(AuditLog, 'before_update')
def receive_before_update(mapper, connection, target):
    raise Exception("CRITICAL COMPLIANCE BREACH: AuditLogs are strictly append-only. Modification is forbidden.")

@event.listens_for(AuditLog, 'before_delete')
def receive_before_delete(mapper, connection, target):
    raise Exception("CRITICAL COMPLIANCE BREACH: AuditLogs are strictly append-only. Deletion is forbidden.")
