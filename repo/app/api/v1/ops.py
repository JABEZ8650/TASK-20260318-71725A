from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.database.models import User
from app.api.deps import RequirePermission
from app.services.audit import log_audit_event
from app.core.response import safe_response

router = APIRouter()

@router.post("/approve", status_code=200)
async def ops_approve_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
    # Strict RBAC enforcement cached via context
    current_user: User = Depends(RequirePermission("workflow:approve"))
) -> Any:
    
    # Example operation
    await log_audit_event(
        db, "WORKFLOW_APPROVED", "Workflow", actor_id=current_user.id, 
        organization_id=current_user.organization_id, entity_id=workflow_id,
        details={"status": "APPROVED"}
    )
    
    return safe_response(
        {"status": "success", "workflow_id": workflow_id, "approved_by": current_user.email},
        current_user,
    )
