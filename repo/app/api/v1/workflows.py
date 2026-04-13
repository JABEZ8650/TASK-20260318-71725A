from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.session import get_db
from app.database.models import User, WorkflowTemplate, WorkflowTemplateVersion, WorkflowInstance, WorkflowTask, UserRole
from app.schemas.workflow import WorkflowTemplateCreate, WorkflowTemplateResponse, WorkflowInstanceCreate, WorkflowInstanceResponse, ResolveTaskRequest
from app.api.deps import get_current_user, RequirePermission
from app.services.audit import log_audit_event
from app.engine.runner import run_workflow
from app.engine.validator import validate_workflow_definition

router = APIRouter()

@router.post("/templates", response_model=WorkflowTemplateResponse)
async def create_template(
    template_in: WorkflowTemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("workflows:manage"))
) -> Any:
    validation_faults = validate_workflow_definition(template_in.definition)
    if validation_faults:
         raise HTTPException(status_code=400, detail={"validation_faults": validation_faults})
         
    template = WorkflowTemplate(
        name=template_in.name,
        definition=template_in.definition,
        organization_id=current_user.organization_id,
        version=1,
        is_active=True
    )
    db.add(template)
    await db.flush()
    
    # Store explicit version snapshot explicitly
    version_snapshot = WorkflowTemplateVersion(
         template_id=template.id,
         organization_id=current_user.organization_id,
         version=template.version,
         definition=template.definition,
         created_by_id=current_user.id
    )
    db.add(version_snapshot)
    await db.commit()
    
    return template
    
@router.post("/templates/{template_id}/versions", response_model=WorkflowTemplateResponse)
async def upgrade_template_version(
    template_id: str,
    template_in: WorkflowTemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("workflows:manage"))
) -> Any:
    
    validation_faults = validate_workflow_definition(template_in.definition)
    if validation_faults:
         raise HTTPException(status_code=400, detail={"validation_faults": validation_faults})
         
    res = await db.execute(select(WorkflowTemplate).where(
        WorkflowTemplate.id == template_id, WorkflowTemplate.organization_id == current_user.organization_id
    ))
    template = res.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found.")
        
    template.definition = template_in.definition
    template.version += 1
    db.add(template)
    
    version_snapshot = WorkflowTemplateVersion(
         template_id=template.id,
         organization_id=current_user.organization_id,
         version=template.version,
         definition=template.definition,
         created_by_id=current_user.id
    )
    db.add(version_snapshot)
    
    await log_audit_event(
         db, "TEMPLATE_UPGRADED", "WorkflowTemplate", actor_id=current_user.id,
         organization_id=current_user.organization_id, entity_id=template.id,
         details={"new_version": template.version}
    )
    await db.commit()
    return template
    
@router.post("/templates/{template_id}/rollback/{target_version}", response_model=WorkflowTemplateResponse)
async def rollback_template_version(
    template_id: str,
    target_version: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("workflows:manage"))
) -> Any:
    
    res = await db.execute(select(WorkflowTemplate).where(
        WorkflowTemplate.id == template_id, WorkflowTemplate.organization_id == current_user.organization_id
    ))
    template = res.scalar_one_or_none()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found.")
        
    v_res = await db.execute(select(WorkflowTemplateVersion).where(
        WorkflowTemplateVersion.template_id == template_id, 
        WorkflowTemplateVersion.version == target_version
    ))
    snapshot = v_res.scalar_one_or_none()
    
    if not snapshot:
        raise HTTPException(status_code=404, detail="Target version snapshot strictly does not exist.")
        
    # Standard Rollback mechanic strictly retrieving snapshot definitions
    template.definition = snapshot.definition
    template.version += 1 # We still increment to track the shift forward
    db.add(template)
    
    # Store new snapshot representing the rollback execution
    new_snapshot = WorkflowTemplateVersion(
         template_id=template.id,
         organization_id=current_user.organization_id,
         version=template.version,
         definition=template.definition,
         created_by_id=current_user.id
    )
    db.add(new_snapshot)
    
    await log_audit_event(
         db, "TEMPLATE_ROLLED_BACK", "WorkflowTemplate", actor_id=current_user.id,
         organization_id=current_user.organization_id, entity_id=template.id,
         details={"restored_from_version": target_version, "new_version_id": template.version}
    )
    await db.commit()
    return template

@router.post("/instances", response_model=WorkflowInstanceResponse)
async def trigger_workflow(
    instance_in: WorkflowInstanceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("workflows:start"))
) -> Any:
    # 0. Idempotency Check (24-hour exact match)
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func
    
    twenty_four_hrs_ago = datetime.now(timezone.utc) - timedelta(hours=24)
    dupe_res = await db.execute(
        select(WorkflowInstance).where(
             WorkflowInstance.business_number == instance_in.business_number,
             WorkflowInstance.organization_id == current_user.organization_id,
             WorkflowInstance.created_at >= twenty_four_hrs_ago
        )
    )
    duplicate_instance = dupe_res.scalar_one_or_none()
    if duplicate_instance:
         # Safely returning identical historical artifact resolving prompt idempotency constraint mappings directly
         return duplicate_instance
         
    # 1. Start instance
    instance = WorkflowInstance(
        template_id=instance_in.template_id,
        organization_id=current_user.organization_id,
        creator_id=current_user.id,
        business_number=instance_in.business_number,
        status="active",
        current_node_id="start",
        payload=instance_in.payload
    )
    db.add(instance)
    await db.commit()
    await db.refresh(instance)
    
    await log_audit_event(
        db, "WORKFLOW_STARTED", "WorkflowInstance", actor_id=current_user.id,
        organization_id=current_user.organization_id, entity_id=instance.id
    )
    
    # 2. Run execution graph asynchronously via Engine Runner!
    await run_workflow(db, instance.id)
    await db.refresh(instance)
    
    return instance

@router.post("/tasks/{task_id}/resolve")
async def resolve_task(
    task_id: str,
    resolve_req: ResolveTaskRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Resolves a pending workflow task and progresses the instance.
    The caller must possess the assigned_role_id OR wildcards.
    """
    task_res = await db.execute(select(WorkflowTask).where(
        WorkflowTask.id == task_id, WorkflowTask.organization_id == current_user.organization_id
    ))
    task = task_res.scalar_one_or_none()
    
    if not task or task.status != "pending":
        raise HTTPException(status_code=400, detail="Task not logically pending in your organization.")
        
    # Check if SLA already manually breached by clock but script hasn't caught it yet
    if task.due_at and datetime.now(timezone.utc) > task.due_at:
        task.status = "sla_breached"
        db.add(task)
        await db.commit()
        raise HTTPException(status_code=400, detail="Task SLA was breached. Execution blocked.")
        
    # RBAC Assignment Check
    user_roles_res = await db.execute(select(UserRole).where(UserRole.user_id == current_user.id))
    user_role_ids = [ur.role_id for ur in user_roles_res.scalars().all()]
    
    # Needs to match attached role_id or user must possess system wildcard permission fallback
    has_access = task.assigned_role_id in user_role_ids
    if not has_access:
        # Check permissions wildcard
        auth = False
        for role in current_user.roles:
             for per in role.permissions:
                 if per.name == "*:*" or per.name == "workflows:override":
                     auth = True
        if not auth:
            raise HTTPException(status_code=403, detail="Forbidden. Missing assigned role.")
            
    # Success, complete the task
    task.status = "completed"
    task.completed_at = datetime.now(timezone.utc)
    task.completed_by_id = current_user.id
    db.add(task)
    
    # Now, figure out the next step for the Instance via the Template graph mapping
    inst_res = await db.execute(select(WorkflowInstance).where(WorkflowInstance.id == task.instance_id))
    instance = inst_res.scalar_one_or_none()
    
    tmplt_res = await db.execute(select(WorkflowTemplate).where(WorkflowTemplate.id == instance.template_id))
    template = tmplt_res.scalar_one_or_none()
    
    current_node = template.definition.get("nodes", {}).get(task.node_id, {})
    
    # Maps resolve_req.action ("approve" -> "on_approve" key)
    edge_key = f"on_{resolve_req.action}"
    next_node = current_node.get(edge_key)
    
    if not next_node:
        raise HTTPException(status_code=400, detail=f"Action '{resolve_req.action}' not defined on this task node.")
        
    instance.current_node_id = next_node
    db.add(instance)
    
    await log_audit_event(
        db, f"WORKFLOW_TASK_{resolve_req.action.upper()}D", "WorkflowTask", actor_id=current_user.id,
        organization_id=instance.organization_id, entity_id=task.id
    )
    
    await db.commit()
    
    # Feed back into the Engine Runner loop to process the next nodes until halt
    await run_workflow(db, instance.id)
    
    return {"status": "resolved", "next_node": instance.current_node_id}

@router.post("/admin/check-slas")
async def force_check_slas(
    db: AsyncSession = Depends(get_db),
    # System Cron endpoint securely bounded
    current_user: User = Depends(RequirePermission("system:cron"))
) -> Any:
    """
    Scans entire DB for pending tasks where due_at < now. 
    Breaches them and updates statuses.
    """
    now_utc = datetime.now(timezone.utc)
    
    breached_res = await db.execute(
        select(WorkflowTask).where(
            WorkflowTask.status == "pending",
            WorkflowTask.due_at <= now_utc
        )
    )
    breached_tasks = breached_res.scalars().all()
    count = 0
    for task in breached_tasks:
        task.status = "sla_breached"
        db.add(task)
        
        # Optionally mark the associated Instance as frozen/escalated
        inst_res = await db.execute(select(WorkflowInstance).where(WorkflowInstance.id == task.instance_id))
        instance = inst_res.scalar_one_or_none()
        if instance:
             instance.status = "sla_frozen" # Custom state
             db.add(instance)
             
        await log_audit_event(
            db, "SLA_BREACHED", "WorkflowTask", 
            organization_id=task.organization_id, entity_id=task.id,
            details={"due_at": str(task.due_at), "breached_at": str(now_utc)}
        )
        count += 1
        
    await db.commit()
    return {"status": "checked", "breached_count": count}
