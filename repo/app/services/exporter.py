import os
import csv
from datetime import datetime, timezone
import logging
from sqlalchemy.future import select
from app.database.session import AsyncSessionLocal
from app.database.models import ExportJob, AuditLog
from app.core.config import settings

logger = logging.getLogger(__name__)

async def run_export_job(job_id: str, payload_filters: dict, payload_fields: list):
    """
    Executes in FastAPI BackgroundTasks thread avoiding HTTP timeouts.
    Extracts Data dynamically, streams directly to secure Volume storage mappings.
    """
    async with AsyncSessionLocal() as db:
        # 1. Fetch Job and flag state Processing
        result = await db.execute(select(ExportJob).where(ExportJob.id == job_id))
        job = result.scalar_one_or_none()
        
        if not job:
             return
             
        job.status = "processing"
        db.add(job)
        await db.commit()
        
        try:
             # Currently we map Phase 7 explicitly to audit_logs testing
             if job.entity_type == "audit_logs":
                  query = select(AuditLog).where(AuditLog.organization_id == job.organization_id)
                  
                  # Map horizontal constraints
                  for key, val in payload_filters.items():
                       if hasattr(AuditLog, key):
                           query = query.where(getattr(AuditLog, key) == val)
                           
                  # Fetch data payload
                  data_res = await db.execute(query)
                  records = data_res.scalars().all()
                  
                  # Default array mapping if none explicit
                  if not payload_fields:
                       payload_fields = ["id", "action_type", "entity_type", "actor_id", "timestamp"]
                       
                  # Write physical bounds to /storage/attachments/
                  safe_file = f"export_{job.id}.csv"
                  physical_path = os.path.join(settings.STORAGE_BASE_PATH, safe_file)
                  
                  with open(physical_path, mode='w', newline='') as file:
                       writer = csv.writer(file)
                       writer.writerow(payload_fields) # Headers
                       
                       SENSITIVE_FIELDS = {"actor_id", "email", "ssn", "contact", "password", "file_hash"}
                       
                       for record in records:
                            row = []
                            for field in payload_fields:
                                 val = str(getattr(record, field, ""))
                                 
                                 # Apply Data Governance Redaction rules matching strict Prompt bounds
                                 if field in SENSITIVE_FIELDS and val:
                                      val = "***REDACTED***"
                                      
                                 # Specifically handle unstructured JSONB data mapping nested keys
                                 if field == "details" and getattr(record, field, None):
                                      import copy
                                      safe_details = copy.deepcopy(getattr(record, field))
                                      for s_field in SENSITIVE_FIELDS:
                                          if s_field in safe_details:
                                               safe_details[s_field] = "***REDACTED***"
                                      val = str(safe_details)
                                      
                                 row.append(val)
                            writer.writerow(row)
                            
             else:
                  raise ValueError("Unsupported entity_type mapping.")
                  
             # 3. Success state
             job.status = "completed"
             job.file_path = physical_path
             job.completed_at = datetime.now(timezone.utc)
             db.add(job)
             
             # Native DB tracking log for compliance requirement
             log_audit = AuditLog(
                  actor_id=job.creator_id,
                  organization_id=job.organization_id,
                  action_type="EXPORT_COMPLETED",
                  entity_type="ExportJob",
                  entity_id=job.id,
                  details={"rows": len(records), "file": safe_file}
             )
             db.add(log_audit)
             await db.commit()
             
        except Exception as e:
             logger.error(f"Background export failed for job {job_id}: {str(e)}")
             job.status = "failed"
             db.add(job)
             # Native DB failure log
             log_audit = AuditLog(
                  actor_id=job.creator_id,
                  organization_id=job.organization_id,
                  action_type="EXPORT_FAILED",
                  entity_type="ExportJob",
                  entity_id=job.id,
                  details={"error": str(e)}
             )
             db.add(log_audit)
             await db.commit()
