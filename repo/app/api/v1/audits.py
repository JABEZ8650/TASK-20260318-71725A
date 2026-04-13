from typing import Any, List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.session import get_db
from app.database.models import User, AuditLog
from app.schemas.audit import AuditLogResponse
from app.api.deps import RequirePermission

router = APIRouter()

@router.get("/", response_model=List[AuditLogResponse])
async def read_audit_logs(
    db: AsyncSession = Depends(get_db),
    # Only Auditors or System Admins should pull raw compliance ledgers
    current_user: User = Depends(RequirePermission("audits:read")),
    skip: int = 0,
    limit: int = 100
) -> Any:
    """
    Search and retrieve completely immutable Audit trails, rigidly bounded
    to the organization of the querying Auditor.
    """
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.organization_id == current_user.organization_id)
        .order_by(AuditLog.timestamp.desc())
        .offset(skip)
        .limit(limit)
    )
    logs = result.scalars().all()
    
    return logs
