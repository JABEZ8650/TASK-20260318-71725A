import os
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.session import get_db
from app.database.models import User, ExportJob, AuditLog
from app.schemas.export import ExportJobCreate, ExportJobResponse
from app.api.deps import RequirePermission, get_current_user
from app.services.exporter import run_export_job
from app.services.audit import log_audit_event

router = APIRouter()

@router.post("/", response_model=ExportJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_export_job(
    export_in: ExportJobCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    # Need generic read permissions over targets to securely request dumps
    current_user: User = Depends(RequirePermission("exports:create"))
) -> Any:
    
    # Secure job instantiation natively returning 202
    job = ExportJob(
         organization_id=current_user.organization_id,
         creator_id=current_user.id,
         entity_type=export_in.entity_type,
         status="pending"
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    
    # Audit trail trigger
    await log_audit_event(
         db, "EXPORT_STARTED", "ExportJob", actor_id=current_user.id,
         organization_id=current_user.organization_id, entity_id=job.id,
         details={"entity": export_in.entity_type, "filters": export_in.filters}
    )
    
    # Mount execution natively off the request loop securely passing ID and parameters
    background_tasks.add_task(run_export_job, job.id, export_in.filters, export_in.fields)
    
    return job
    
@router.get("/{job_id}", response_model=ExportJobResponse)
async def get_export_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    
    # Secure bound mapping tracking
    res = await db.execute(select(ExportJob).where(
        ExportJob.id == job_id, ExportJob.organization_id == current_user.organization_id
    ))
    job = res.scalar_one_or_none()
    
    if not job:
         raise HTTPException(status_code=404, detail="Job not found in this organization.")
         
    return job
    
@router.get("/{job_id}/download", response_class=FileResponse)
async def download_export_payload(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    
    res = await db.execute(select(ExportJob).where(
        ExportJob.id == job_id, ExportJob.organization_id == current_user.organization_id
    ))
    job = res.scalar_one_or_none()
    
    if not job:
         raise HTTPException(status_code=404, detail="Job not found in this organization.")
         
    if job.status != "completed" or not job.file_path:
         raise HTTPException(status_code=400, detail=f"Export artifact is not available. Status: {job.status}")
         
    if not os.path.exists(job.file_path):
         raise HTTPException(status_code=500, detail="Internal server error mapping file physical artifact.")
    
    # Return streaming native FileResponse
    filename = os.path.basename(job.file_path)
    return FileResponse(path=job.file_path, media_type="text/csv", filename=filename)
