from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.session import get_db
from app.database.models import Organization, User
from app.schemas.organization import OrganizationCreate, Organization as OrganizationSchema
from app.api.deps import get_current_user
from app.services.audit import log_audit_event

router = APIRouter()

@router.post("", response_model=OrganizationSchema)
async def create_organization(
    org_in: OrganizationCreate,
    db: AsyncSession = Depends(get_db)
    # Intentionally open or optionally bounded. Based on requirement:
    # "Organization creation" - usually anyone can create one to start an account.
) -> Any:
    """
    Create new organization.
    """
    result = await db.execute(select(Organization).where(Organization.name == org_in.name))
    if result.scalar_one_or_none():
         raise HTTPException(
            status_code=400,
            detail="Organization name already registered.",
        )
         
    org = Organization(name=org_in.name)
    db.add(org)
    await db.commit()
    
    await log_audit_event(
        db=db,
        action_type="ORGANIZATION_CREATED",
        entity_type="Organization",
        organization_id=org.id,
        entity_id=org.id,
        details={"name": org.name}
    )
    
    return org

@router.post("/join", response_model=OrganizationSchema)
async def join_organization(
    organization_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    User joins an organization.
    In this design, we bind them permanently or swap their active tenant.
    For now, simply update the current_user's organization_id.
    """
    result = await db.execute(select(Organization).where(Organization.id == organization_id))
    org = result.scalar_one_or_none()
    
    if not org:
        raise HTTPException(
            status_code=404,
            detail="The organization with this id does not exist.",
        )
        
    old_org = current_user.organization_id
    current_user.organization_id = org.id
    db.add(current_user)
    
    await log_audit_event(
        db=db,
        action_type="ORGANIZATION_JOINED",
        entity_type="Organization",
        actor_id=current_user.id,
        organization_id=org.id,
        entity_id=org.id,
        details={"previous_org_id": old_org}
    )
    
    await db.commit()
    return org
