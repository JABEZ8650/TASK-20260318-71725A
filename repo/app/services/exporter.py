import copy
import csv
import logging
import os
from datetime import datetime, timezone

from sqlalchemy.future import select

from app.core.config import settings
from app.database.models import AuditLog, DataLineage, ExportJob, User, WorkflowInstance
from app.database.session import AsyncSessionLocal
from app.utils.desensitizer import mask_email

logger = logging.getLogger(__name__)

EXPORT_ENTITY_POLICIES: dict[str, dict[str, set[str]]] = {
    "audit_logs": {
        "allowed_fields": {
            "id",
            "actor_id",
            "action_type",
            "entity_type",
            "entity_id",
            "details",
            "timestamp",
        },
        "default_fields": {"id", "action_type", "entity_type", "actor_id", "timestamp"},
        "allowed_filters": {"action_type", "entity_type", "actor_id"},
    },
    "users": {
        "allowed_fields": {
            "id",
            "organization_id",
            "is_active",
            "failed_login_attempts",
            "locked_until",
            "created_at",
            "updated_at",
            "username",
            "email",
        },
        "default_fields": {"id", "is_active", "created_at", "updated_at"},
        "allowed_filters": {"is_active"},
    },
    "workflow_instances": {
        "allowed_fields": {
            "id",
            "template_id",
            "organization_id",
            "creator_id",
            "business_number",
            "status",
            "current_node_id",
            "payload",
            "created_at",
            "updated_at",
        },
        "default_fields": {
            "id",
            "status",
            "business_number",
            "template_id",
            "created_at",
            "updated_at",
        },
        "allowed_filters": {"status", "template_id", "creator_id", "business_number"},
    },
}


def resolve_export_fields(entity_type: str, requested_fields: list[str] | None) -> list[str]:
    policy = EXPORT_ENTITY_POLICIES.get(entity_type)
    if not policy:
        raise ValueError("Unsupported entity_type mapping.")

    fields = requested_fields or []
    if not fields:
        return sorted(policy["default_fields"])

    unknown = [field for field in fields if field not in policy["allowed_fields"]]
    if unknown:
        raise ValueError(f"Fields are not exportable for '{entity_type}': {unknown}")
    return fields


def resolve_export_filters(entity_type: str, requested_filters: dict | None) -> dict:
    policy = EXPORT_ENTITY_POLICIES.get(entity_type)
    if not policy:
        raise ValueError("Unsupported entity_type mapping.")

    filters = requested_filters or {}
    unknown = [field for field in filters.keys() if field not in policy["allowed_filters"]]
    if unknown:
        raise ValueError(f"Filters are not allowed for '{entity_type}': {unknown}")
    return filters


SENSITIVE_FIELDS = {
    "actor_id",
    "email",
    "username",
    "ssn",
    "contact",
    "password",
    "file_hash",
}


def _cell_value(
    field: str,
    raw_val: object,
    *,
    can_export_sensitive: bool,
) -> str:
    if field in SENSITIVE_FIELDS and raw_val is not None and str(raw_val) != "":
        if not can_export_sensitive:
            if field == "email":
                return mask_email(str(raw_val))
            return "***REDACTED***"
    if field == "details" and isinstance(raw_val, dict):
        safe_details = copy.deepcopy(raw_val)
        for s_field in SENSITIVE_FIELDS:
            if s_field in safe_details and not can_export_sensitive:
                safe_details[s_field] = "***REDACTED***"
        return str(safe_details)
    if field == "payload" and isinstance(raw_val, dict):
        safe_payload = copy.deepcopy(raw_val)
        for s_field in SENSITIVE_FIELDS:
            if s_field in safe_payload and not can_export_sensitive:
                safe_payload[s_field] = "***REDACTED***"
        return str(safe_payload)
    if raw_val is None:
        return ""
    return str(raw_val)


def _row_for_record(record: object, payload_fields: list[str], *, can_export_sensitive: bool) -> list[str]:
    row: list[str] = []
    for field in payload_fields:
        raw_val = getattr(record, field, None)
        row.append(_cell_value(field, raw_val, can_export_sensitive=can_export_sensitive))
    return row


async def run_export_job(
    job_id: str,
    payload_filters: dict,
    payload_fields: list,
    actor_permissions: list[str] | None = None,
):
    """
    Executes in FastAPI BackgroundTasks thread avoiding HTTP timeouts.
    Extracts Data dynamically, streams directly to secure Volume storage mappings.
    """
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ExportJob).where(ExportJob.id == job_id))
        job = result.scalar_one_or_none()

        if not job:
            return

        job.status = "processing"
        db.add(job)
        await db.commit()

        records: list = []
        physical_path = ""
        safe_file = f"export_{job.id}.csv"

        try:
            payload_filters = resolve_export_filters(job.entity_type, payload_filters)
            payload_fields = resolve_export_fields(job.entity_type, payload_fields)

            query = None
            if job.entity_type == "audit_logs":
                query = select(AuditLog).where(AuditLog.organization_id == job.organization_id)
                model = AuditLog
            elif job.entity_type == "users":
                query = select(User).where(User.organization_id == job.organization_id)
                model = User
            elif job.entity_type == "workflow_instances":
                query = select(WorkflowInstance).where(
                    WorkflowInstance.organization_id == job.organization_id
                )
                model = WorkflowInstance
            else:
                raise ValueError("Unsupported entity_type mapping.")

            for key, val in payload_filters.items():
                if hasattr(model, key):
                    query = query.where(getattr(model, key) == val)

            data_res = await db.execute(query)
            records = list(data_res.scalars().all())

            physical_path = os.path.join(settings.STORAGE_BASE_PATH, safe_file)

            can_export_sensitive = bool(actor_permissions) and (
                "*:*" in actor_permissions or "exports:sensitive_read" in actor_permissions
            )

            with open(physical_path, mode="w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(payload_fields)
                for record in records:
                    writer.writerow(
                        _row_for_record(record, payload_fields, can_export_sensitive=can_export_sensitive)
                    )

            job.status = "completed"
            job.file_path = physical_path
            job.completed_at = datetime.now(timezone.utc)
            db.add(job)

            log_audit = AuditLog(
                actor_id=job.creator_id,
                organization_id=job.organization_id,
                action_type="EXPORT_COMPLETED",
                entity_type="ExportJob",
                entity_id=job.id,
                details={"rows": len(records), "file": safe_file},
            )
            db.add(log_audit)
            await db.commit()

        except Exception:
            logger.exception("Background export failed for job %s", job_id)
            job.status = "failed"
            db.add(job)
            log_audit = AuditLog(
                actor_id=job.creator_id,
                organization_id=job.organization_id,
                action_type="EXPORT_FAILED",
                entity_type="ExportJob",
                entity_id=job.id,
                details={"error_code": "EXPORT_FAILED_INTERNAL"},
            )
            db.add(log_audit)
            await db.commit()
            return

        db.add(
            DataLineage(
                organization_id=job.organization_id,
                source_type=job.entity_type,
                source_id=job.id,
                target_type="export_file",
                target_id=job.file_path or "",
                trace_id=f"export:{job.id}",
            )
        )
        await db.commit()
