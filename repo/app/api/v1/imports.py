from fastapi import APIRouter, Depends, HTTPException
from typing import Any, List, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import RequirePermission
from app.database.session import get_db
from app.database.models import User, BatchImport, BatchImportError, WorkflowTemplate, WorkflowTemplateVersion
from app.engine.validator import validate_workflow_definition
from app.services.audit import log_audit_event
from pydantic import BaseModel

router = APIRouter()

class BulkTemplateImportRequest(BaseModel):
    templates: List[Dict[str, Any]]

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
    
    for idx, template_payload in enumerate(batch_req.templates):
        # Expected Dict shape: {"name": "Example", "definition": {...}}
        name = template_payload.get("name")
        definition = template_payload.get("definition")
        
        if not name or not definition:
             error = BatchImportError(
                  batch_id=batch.id, record_index=idx, error_message="Missing 'name' or 'definition' keys", raw_payload=template_payload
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
         template_payload = err.raw_payload
         name = template_payload.get("name")
         definition = template_payload.get("definition")
         
         # Execute re-validation mapping
         validation_faults = validate_workflow_definition(definition)
         if validation_faults:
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
