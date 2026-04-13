from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database.models import WorkflowInstance, WorkflowTemplate, WorkflowTask, Role
from app.engine.evaluator import evaluate_condition
from app.services.audit import log_audit_event

async def run_workflow(db: AsyncSession, instance_id: str):
    """
    Traverses the workflow template nodes starting from current_node_id.
    Executes conditionals iteratively until halting on a `task` node or reaching an `end` node.
    """
    # Fetch instance
    inst_result = await db.execute(select(WorkflowInstance).where(WorkflowInstance.id == instance_id))
    instance = inst_result.scalar_one_or_none()
    if not instance or instance.status != "active":
        return
        
    # Fetch template
    tmplt_result = await db.execute(
        select(WorkflowTemplate).where(
            WorkflowTemplate.id == instance.template_id,
            WorkflowTemplate.organization_id == instance.organization_id,
        )
    )
    template = tmplt_result.scalar_one_or_none()
    if not template:
        instance.status = "failed"
        db.add(instance)
        await db.commit()
        await log_audit_event(
            db,
            "WORKFLOW_FAILED",
            "WorkflowInstance",
            organization_id=instance.organization_id,
            entity_id=instance.id,
            details={"reason": "Template not found in organization boundary"},
        )
        return
        
    nodes = template.definition.get("nodes", {})
    
    while True:
        current_node_id = instance.current_node_id
        if current_node_id not in nodes:
            # Reached a dead end organically or invalid definition
            instance.status = "failed"
            db.add(instance)
            await db.commit()
            await log_audit_event(db, "WORKFLOW_FAILED", "WorkflowInstance", organization_id=instance.organization_id, entity_id=instance.id, details={"reason": "Node not found"})
            break
            
        node = nodes[current_node_id]
        node_type = node.get("type")
        
        if node_type == "start":
            next_node = node.get("next")
            instance.current_node_id = next_node
            db.add(instance)
            await db.commit()
            
        elif node_type == "condition":
            condition = node.get("condition")
            is_true = evaluate_condition(condition, instance.payload)
            next_node = node.get("on_true") if is_true else node.get("on_false")
            instance.current_node_id = next_node
            db.add(instance)
            await db.commit()
            
        elif node_type == "task":
            # Supports single, joint, and parallel approvals.
            mode = node.get("approval_mode", "single")
            role_names = node.get("role_names") or []
            if not role_names and node.get("role_name"):
                role_names = [node.get("role_name")]
            if not role_names:
                role_names = ["reviewer"]

            sla_hours = node.get("sla_hours", 48)
            reminder_hours_before = node.get("reminder_hours_before", 12)
            due_at = datetime.now(timezone.utc) + timedelta(hours=sla_hours)
            reminder_due_at = due_at - timedelta(hours=reminder_hours_before)

            for role_name in role_names:
                role_req = await db.execute(
                    select(Role).where(
                        Role.name == role_name,
                        Role.organization_id == instance.organization_id,
                    )
                )
                role = role_req.scalar_one_or_none()
                task = WorkflowTask(
                    instance_id=instance.id,
                    organization_id=instance.organization_id,
                    assigned_role_id=role.id if role else None,
                    node_id=current_node_id,
                    status="pending",
                    due_at=due_at,
                    reminder_due_at=reminder_due_at,
                )
                db.add(task)
                await db.flush()
                await log_audit_event(
                    db,
                    "WORKFLOW_TASK_CREATED",
                    "WorkflowTask",
                    organization_id=instance.organization_id,
                    entity_id=task.id,
                    details={
                        "node_id": current_node_id,
                        "role": role_name,
                        "due_at": str(due_at),
                        "mode": mode,
                    },
                )
            await db.commit()
            break
            
        elif node_type == "end":
            end_status = node.get("status", "completed") # e.g. approved or rejected
            instance.status = end_status
            db.add(instance)
            await db.commit()
            
            await log_audit_event(
                db, "WORKFLOW_COMPLETED", "WorkflowInstance", 
                organization_id=instance.organization_id, entity_id=instance.id, 
                details={"final_status": end_status}
            )
            break
            
        else:
            instance.status = "failed"
            db.add(instance)
            await db.commit()
            break
