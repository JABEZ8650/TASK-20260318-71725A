from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, String, cast, Float

from app.database.session import get_db
from app.database.models import User, WorkflowInstance, WorkflowTask, Attachment, AuditLog
from app.schemas.analytics import DashboardSummaryResponse, WorkflowAnalytics, TaskAnalytics, UserAnalytics, AttachmentAnalytics
from app.api.deps import RequirePermission
from app.core.response import safe_response

router = APIRouter()


@router.get("/medical-ops")
async def get_medical_ops_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("analytics:read")),
) -> Any:
    """
    Domain-aligned operational metrics backed by workflow/audit artifacts.
    """
    org_id = current_user.organization_id
    activity_res = await db.execute(
        select(func.count(AuditLog.id)).where(AuditLog.organization_id == org_id)
    )
    message_reach_res = await db.execute(
        select(func.count(Attachment.id)).where(Attachment.organization_id == org_id)
    )
    sla_res = await db.execute(
        select(func.count(WorkflowTask.id)).where(
            WorkflowTask.organization_id == org_id, WorkflowTask.status == "sla_breached"
        )
    )
    attendance_anomaly_res = await db.execute(
        select(func.count(WorkflowTask.id)).where(
            WorkflowTask.organization_id == org_id, WorkflowTask.status == "pending"
        )
    )
    return {
        "activity_events": activity_res.scalar() or 0,
        "message_reach_count": message_reach_res.scalar() or 0,
        "work_order_sla_breaches": sla_res.scalar() or 0,
        "attendance_anomalies": attendance_anomaly_res.scalar() or 0,
    }


@router.get("/search")
async def search_medical_operations(
    keyword: str | None = Query(default=None, min_length=2),
    appointment_id: str | None = Query(default=None),
    patient_id: str | None = Query(default=None),
    doctor_id: str | None = Query(default=None),
    min_expense: float | None = Query(default=None, ge=0),
    max_expense: float | None = Query(default=None, ge=0),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="created_at", pattern="^(created_at|updated_at|business_number)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("analytics:read")),
) -> Any:
    """
    Multi-criteria search across workflow payload for appointment/patient/doctor/expense fields.
    """
    org_id = current_user.organization_id
    query = select(WorkflowInstance).where(WorkflowInstance.organization_id == org_id)

    if keyword:
        search_pattern = f"%{keyword}%"
        query = query.where(cast(WorkflowInstance.payload, String).ilike(search_pattern))
    if appointment_id:
        query = query.where(cast(WorkflowInstance.payload["appointment_id"].astext, String) == appointment_id)
    if patient_id:
        query = query.where(cast(WorkflowInstance.payload["patient_id"].astext, String) == patient_id)
    if doctor_id:
        query = query.where(cast(WorkflowInstance.payload["doctor_id"].astext, String) == doctor_id)
    if min_expense is not None:
        query = query.where(cast(WorkflowInstance.payload["expense"].astext, Float) >= min_expense)
    if max_expense is not None:
        query = query.where(cast(WorkflowInstance.payload["expense"].astext, Float) <= max_expense)
    if status:
        query = query.where(WorkflowInstance.status == status)

    sort_column = getattr(WorkflowInstance, sort_by)
    if sort_order == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    offset = (page - 1) * page_size
    paged_query = query.offset(offset).limit(page_size)
    matches = await db.execute(paged_query)
    rows = matches.scalars().all()

    total_count_res = await db.execute(select(func.count()).select_from(query.subquery()))
    total_count = total_count_res.scalar() or 0

    return safe_response({
        "count": len(rows),
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "results": [
            {
                "workflow_id": row.id,
                "business_number": row.business_number,
                "status": row.status,
                "payload": row.payload,
            }
            for row in rows
        ],
    }, current_user)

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
