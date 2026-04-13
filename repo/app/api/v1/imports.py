import json
import os
from datetime import datetime, date, timezone
from fastapi import APIRouter, Depends, HTTPException
from typing import Any, List, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.api.deps import RequirePermission
from app.core.config import settings
from app.database.session import get_db
from app.database.models import (
    User,
    Role,
    Permission,
    UserRole,
    WorkflowTemplate,
    WorkflowTemplateVersion,
    WorkflowInstance,
    WorkflowTask,
    Attachment,
    ExportJob,
    BatchImport,
    BatchImportError,
    AuditLog,
    BackupSnapshot,
    DataLineage,
)
from app.engine.validator import validate_workflow_definition
from app.services.audit import log_audit_event
from pydantic import BaseModel

router = APIRouter()
MAX_RETRY_PER_ERROR = 3
MAX_TEMPLATE_NAME_LENGTH = 128
BACKUP_DIRECTORY_NAME = "backups"

class BulkTemplateImportRequest(BaseModel):
    templates: List[Dict[str, Any]]


def validate_template_quality(template_payload: Dict[str, Any], seen_names: set[str] | None = None) -> list[str]:
    faults: list[str] = []
    name = template_payload.get("name")
    definition = template_payload.get("definition")

    if not isinstance(name, str) or not name.strip():
        faults.append("Template 'name' must be a non-empty string")
    elif len(name.strip()) > MAX_TEMPLATE_NAME_LENGTH:
        faults.append(f"Template 'name' exceeds {MAX_TEMPLATE_NAME_LENGTH} characters")

    if seen_names is not None and isinstance(name, str) and name.strip():
        normalized_name = name.strip().lower()
        if normalized_name in seen_names:
            faults.append("Duplicate template name in batch payload")
        else:
            seen_names.add(normalized_name)

    if not isinstance(definition, dict):
        faults.append("Template 'definition' must be an object")

    return faults


def _serialize_row(instance: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    for column in instance.__table__.columns:
        value = getattr(instance, column.name)
        if isinstance(value, datetime):
            payload[column.name] = value.isoformat()
        elif isinstance(value, date):
            payload[column.name] = value.isoformat()
        else:
            payload[column.name] = value
    return payload


async def _fetch_org_rows(db: AsyncSession, model: Any, organization_id: str) -> list[Dict[str, Any]]:
    result = await db.execute(select(model).where(model.organization_id == organization_id))
    return [_serialize_row(row) for row in result.scalars().all()]

@router.post("/templates")
async def bulk_import_templates(
    batch_req: BulkTemplateImportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("workflows:manage"))
) -> Any:
    # 1. Initialize Batch tracking securely mapped
    batch = BatchImport(
         organization_id=current_user.organization_id,
         uploader_id=current_user.id,
         total_records=len(batch_req.templates)
    )
    db.add(batch)
    await db.flush()
    
    success_count = 0
    fail_count = 0
    
    seen_names: set[str] = set()
    for idx, template_payload in enumerate(batch_req.templates):
        # Expected Dict shape: {"name": "Example", "definition": {...}}
        name = template_payload.get("name")
        definition = template_payload.get("definition")
        
        quality_faults = validate_template_quality(template_payload, seen_names)
        if quality_faults:
             error = BatchImportError(
                  batch_id=batch.id,
                  record_index=idx,
                  error_message=f"Quality faults: {quality_faults}",
                  raw_payload=template_payload
             )
             db.add(error)
             fail_count += 1
             continue
             
        # Execute strict data governance loop mapping structurally
        validation_faults = validate_workflow_definition(definition)
        if validation_faults:
             error = BatchImportError(
                  batch_id=batch.id, record_index=idx, error_message=f"Structural faults: {validation_faults}", raw_payload=template_payload
             )
             db.add(error)
             fail_count += 1
             continue
             
        # Passed validation, execute physical mappings natively resolving prompt bounds
        template = WorkflowTemplate(
             name=name, definition=definition, version=1, is_active=True, organization_id=current_user.organization_id
        )
        db.add(template)
        await db.flush()
        
        snapshot = WorkflowTemplateVersion(
             template_id=template.id, organization_id=current_user.organization_id,
             version=template.version, definition=template.definition, created_by_id=current_user.id
        )
        db.add(snapshot)
        db.add(
            DataLineage(
                organization_id=current_user.organization_id,
                source_type="batch_import",
                source_id=batch.id,
                target_type="workflow_template",
                target_id=template.id,
                trace_id=f"import:{batch.id}:{idx}",
            )
        )
        success_count += 1
        
    # Finalize batch logic
    batch.successful_records = success_count
    batch.failed_records = fail_count
    batch.status = "completed"
    db.add(batch)
    
    await log_audit_event(
         db, "BATCH_IMPORT_EXECUTED", "BatchImport", actor_id=current_user.id,
         organization_id=current_user.organization_id, entity_id=batch.id,
         details={"total": batch.total_records, "success": success_count, "failed": fail_count}
    )
    await db.commit()
    
    return {
         "batch_id": batch.id,
         "total": batch.total_records,
         "success": success_count,
         "failed": fail_count
    }

@router.post("/admin/governance/archive")
async def archive_old_instances(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("system:cron"))
) -> Any:
    """
    Data Governance: 30-day archiving for older Workflow Instances.
    """
    from datetime import datetime, timedelta, timezone
    from sqlalchemy.future import select
    from app.database.models import WorkflowInstance
    
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    
    # Soft archiving mapping (status update) or strict deletion based on org policy 
    res = await db.execute(
        select(WorkflowInstance).where(
             WorkflowInstance.organization_id == current_user.organization_id,
             WorkflowInstance.created_at <= thirty_days_ago,
             WorkflowInstance.status.in_(['completed', 'rejected', 'failed'])
        )
    )
    instances = res.scalars().all()
    count = 0
    for inst in instances:
         inst.status = "archived"
         db.add(inst)
         count += 1
         
    await log_audit_event(
        db, "DATA_ARCHIVED", "WorkflowInstance", actor_id=current_user.id,
        organization_id=current_user.organization_id, details={"archived_count": count}
    )
    await db.commit()
    return {"status": "success", "archived_count": count}


@router.post("/admin/imports/{batch_id}/retry")
async def retry_failed_import_batch(
    batch_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("workflows:manage"))
) -> Any:
    """
    Data Governance: Scheduling retries for failed validations during bulk import.
    """
    from sqlalchemy.future import select
    res = await db.execute(
         select(BatchImport).where(
              BatchImport.id == batch_id, 
              BatchImport.organization_id == current_user.organization_id
         )
    )
    batch = res.scalar_one_or_none()
    
    if not batch:
         raise HTTPException(status_code=404, detail="Batch run not found.")
         
    errors_res = await db.execute(
         select(BatchImportError).where(BatchImportError.batch_id == batch_id)
    )
    errors = errors_res.scalars().all()
    
    if not errors:
         return {"status": "no_errors_to_retry", "success": 0, "failed": 0}
         
    success_count = 0
    fail_count = 0
    
    for err in errors:
         if err.retry_count >= MAX_RETRY_PER_ERROR:
             fail_count += 1
             continue

         template_payload = err.raw_payload
         name = template_payload.get("name")
         definition = template_payload.get("definition")

         quality_faults = validate_template_quality(template_payload)
         if quality_faults:
             err.retry_count += 1
             err.error_message = f"Quality faults persist: {quality_faults}"
             db.add(err)
             fail_count += 1
             continue
         
         # Execute re-validation mapping
         validation_faults = validate_workflow_definition(definition)
         if validation_faults:
             err.retry_count += 1
             err.error_message = f"Structural faults persist: {validation_faults}"
             db.add(err)
             fail_count += 1
             continue
             
         # Passed retry! Natively create it.
         template = WorkflowTemplate(
              name=name, definition=definition, version=1, is_active=True, organization_id=current_user.organization_id
         )
         db.add(template)
         await db.flush()
         
         snapshot = WorkflowTemplateVersion(
              template_id=template.id, organization_id=current_user.organization_id,
              version=template.version, definition=template.definition, created_by_id=current_user.id
         )
         db.add(snapshot)
         
         # Delete the error trace successfully
         await db.delete(err)
         success_count += 1
         
    # Finalize batch update
    batch.successful_records += success_count
    batch.failed_records = batch.failed_records - success_count
    batch.status = "retry_completed" if batch.failed_records == 0 else "partial_retry_completed"
    db.add(batch)
    
    await log_audit_event(
         db, "BATCH_IMPORT_RETRY", "BatchImport", actor_id=current_user.id,
         organization_id=current_user.organization_id, entity_id=batch.id,
         details={"success": success_count, "failed_persist": fail_count}
    )
    await db.commit()
    
    return {
         "batch_id": batch.id,
         "retry_success": success_count,
         "retry_failed": fail_count
    }


@router.post("/admin/governance/backup")
async def run_daily_full_backup(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("system:cron"))
) -> Any:
    today = date.today()
    existing_res = await db.execute(
        select(BackupSnapshot).where(
            BackupSnapshot.organization_id == current_user.organization_id,
            BackupSnapshot.backup_date == today,
            BackupSnapshot.status == "completed",
        )
    )
    existing = existing_res.scalar_one_or_none()
    if existing:
        return {
            "status": "already_backed_up",
            "backup_id": existing.id,
            "backup_date": existing.backup_date.isoformat(),
            "file_path": existing.file_path,
            "record_count": existing.record_count,
        }

    backup_payload: Dict[str, Any] = {
        "organization_id": current_user.organization_id,
        "backup_date": today.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tables": {},
    }
    table_models = {
        "users": User,
        "roles": Role,
        "user_roles": UserRole,
        "workflow_templates": WorkflowTemplate,
        "workflow_template_versions": WorkflowTemplateVersion,
        "workflow_instances": WorkflowInstance,
        "workflow_tasks": WorkflowTask,
        "attachments": Attachment,
        "export_jobs": ExportJob,
        "batch_imports": BatchImport,
        "batch_import_errors": BatchImportError,
        "audit_logs": AuditLog,
    }

    total_records = 0
    for table_name, model in table_models.items():
        rows = await _fetch_org_rows(db, model, current_user.organization_id)
        total_records += len(rows)
        backup_payload["tables"][table_name] = rows

    permissions_res = await db.execute(select(Permission))
    permission_rows = [_serialize_row(row) for row in permissions_res.scalars().all()]
    total_records += len(permission_rows)
    backup_payload["tables"]["permissions"] = permission_rows

    backup_root = os.path.join(settings.STORAGE_BASE_PATH, BACKUP_DIRECTORY_NAME)
    os.makedirs(backup_root, exist_ok=True)
    backup_filename = f"backup_{current_user.organization_id}_{today.isoformat()}.json"
    backup_path = os.path.join(backup_root, backup_filename)

    with open(backup_path, "w", encoding="utf-8") as handle:
        json.dump(backup_payload, handle, ensure_ascii=True, indent=2)

    snapshot = BackupSnapshot(
        organization_id=current_user.organization_id,
        created_by_id=current_user.id,
        backup_date=today,
        status="completed",
        file_path=backup_path,
        record_count=total_records,
    )
    db.add(snapshot)

    await log_audit_event(
        db,
        "DATA_BACKUP_COMPLETED",
        "BackupSnapshot",
        actor_id=current_user.id,
        organization_id=current_user.organization_id,
        entity_id=snapshot.id,
        details={"backup_date": today.isoformat(), "records": total_records, "file": backup_filename},
    )
    await db.commit()
    await db.refresh(snapshot)

    return {
        "status": "success",
        "backup_id": snapshot.id,
        "backup_date": snapshot.backup_date.isoformat(),
        "record_count": snapshot.record_count,
        "file_path": snapshot.file_path,
    }
