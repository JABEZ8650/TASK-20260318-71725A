import logging
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.models import AuditLog

# Setup operational logging to stdout
logger = logging.getLogger("audit")
logger.setLevel(logging.INFO)
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
ch.setFormatter(formatter)
logger.addHandler(ch)

async def log_audit_event(
    db: AsyncSession,
    action_type: str,
    entity_type: str,
    actor_id: Optional[str] = None,
    organization_id: Optional[str] = None,
    entity_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None
):
    """
    Logs comprehensive compliance audit events into DB and stdout.
    Satisfies operational visibility and permanent records.
    """
    # 1. Operational Visibility (stdout)
    log_msg = f"AUDIT | action={action_type} | entity={entity_type} | id={entity_id} | actor={actor_id} | org={organization_id}"
    logger.info(log_msg)
    
    # 2. Permanent Record (DB)
    audit_record = AuditLog(
        actor_id=actor_id,
        organization_id=organization_id,
        action_type=action_type,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details
    )
    db.add(audit_record)
    await db.commit()
