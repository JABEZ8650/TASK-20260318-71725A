from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func

from app.database.session import get_db
from app.database.models import User, WorkflowInstance, WorkflowTask, Attachment, AuditLog
from app.schemas.analytics import DashboardSummaryResponse, WorkflowAnalytics, TaskAnalytics, UserAnalytics, AttachmentAnalytics
from app.api.deps import RequirePermission

router = APIRouter()

@router.get("/dashboard", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    db: AsyncSession = Depends(get_db),
    # Require generic analytics read mapping
    current_user: User = Depends(RequirePermission("analytics:read"))
) -> Any:
    
    org_id = current_user.organization_id
    
    # 1. Workflows
    wf_res = await db.execute(
        select(WorkflowInstance.status, func.count(WorkflowInstance.id))
        .where(WorkflowInstance.organization_id == org_id)
        .group_by(WorkflowInstance.status)
    )
    wf_counts = wf_res.all()
    
    wf_by_status = {status: count for status, count in wf_counts}
    wf_total = sum(wf_by_status.values())
    
    # 2. Tasks
    task_res = await db.execute(
        select(WorkflowTask.status, func.count(WorkflowTask.id))
        .where(WorkflowTask.organization_id == org_id)
        .group_by(WorkflowTask.status)
    )
    task_counts = task_res.all()
    
    task_by_status = {status: count for status, count in task_counts}
    task_total = sum(task_by_status.values())
    sla_breach_count = task_by_status.get("sla_breached", 0)
    
    # Task Resolution Averages
    avg_res = await db.execute(
        select(func.avg(func.extract('epoch', WorkflowTask.completed_at - WorkflowTask.created_at)))
        .where(WorkflowTask.organization_id == org_id, WorkflowTask.status == 'completed')
    )
    avg_seconds = avg_res.scalar() or 0.0
    avg_task_resolution_hours = round(avg_seconds / 3600.0, 2)
    
    # 3. Users
    user_res = await db.execute(
        select(func.count(User.id))
        .where(User.organization_id == org_id, User.is_active == True)
    )
    user_count = user_res.scalar() or 0
    
    # Active anomaly - seats recently active (last 24 hrs)
    from datetime import datetime, timedelta, timezone
    twenty_four_hrs_ago = datetime.now(timezone.utc) - timedelta(hours=24)
    active_res = await db.execute(
        select(func.count(User.id))
        .where(User.organization_id == org_id, User.updated_at >= twenty_four_hrs_ago)
    )
    active_seats = active_res.scalar() or 0
    
    # 4. Attachments
    att_res = await db.execute(
        select(func.count(Attachment.id), func.sum(Attachment.size_bytes))
        .where(Attachment.organization_id == org_id)
    )
    att_count, att_bytes = att_res.first()
    
    return DashboardSummaryResponse(
         organization_id=org_id,
         workflows=WorkflowAnalytics(total=wf_total, by_status=wf_by_status),
         tasks=TaskAnalytics(total=task_total, by_status=task_by_status, sla_breach_count=sla_breach_count),
         avg_task_resolution_hours=avg_task_resolution_hours,
         users=UserAnalytics(total_active_seats=user_count, recently_active_seats=active_seats),
         attachments=AttachmentAnalytics(total_files=att_count or 0, total_bytes=att_bytes or 0)
    )
