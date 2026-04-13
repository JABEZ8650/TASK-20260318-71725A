import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.session import get_db
from app.database.models import Organization, User, OrganizationInvite, UserRole
from app.schemas.organization import (
    OrganizationCreate,
    Organization as OrganizationSchema,
    OrganizationCreateResult,
    OrganizationInviteCreate,
    OrganizationJoinRequest,
)
from app.api.deps import get_current_user
from app.services.audit import log_audit_event
from app.core.security import sensitive_lookup_hash, create_access_token
from app.services.org_tenancy import ensure_baseline_permissions, ensure_canonical_roles_for_org

router = APIRouter()


@router.post("", response_model=OrganizationCreateResult)
async def create_organization(
    org_in: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Create a new organization (tenant). Requires authentication.
    The creator is moved into the new tenant as administrator; a new JWT is returned.
    """
    result = await db.execute(
        select(Organization).where(
            (Organization.name == org_in.name)
            | (Organization.organization_code == org_in.organization_code)
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="Organization name or code already registered.",
        )

    org = Organization(
        name=org_in.name,
        organization_code=org_in.organization_code,
        created_by_id=current_user.id,
    )
    db.add(org)
    await db.flush()

    permissions_by_name = await ensure_baseline_permissions(db)
    roles_by_name = await ensure_canonical_roles_for_org(db, org.id, permissions_by_name)
    admin_role = roles_by_name["administrator"]

    await db.execute(delete(UserRole).where(UserRole.user_id == current_user.id))
    current_user.organization_id = org.id
    db.add(
        UserRole(
            user_id=current_user.id,
            role_id=admin_role.id,
            organization_id=org.id,
        )
    )
    db.add(current_user)

    await log_audit_event(
        db=db,
        action_type="ORGANIZATION_CREATED",
        entity_type="Organization",
        actor_id=current_user.id,
        organization_id=org.id,
        entity_id=org.id,
        details={"name": org.name, "created_by_id": current_user.id},
    )

    await db.commit()
    await db.refresh(org)

    access_token = create_access_token(
        subject=current_user.id,
        organization_id=org.id,
    )
    return OrganizationCreateResult(
        organization=OrganizationSchema.model_validate(org),
        access_token=access_token,
        token_type="bearer",
    )


@router.post("/join", response_model=OrganizationSchema)
async def join_organization(
    join_in: OrganizationJoinRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    User joins an organization.
    In this design, we bind them permanently or swap their active tenant.
    For now, simply update the current_user's organization_id.
    """
    invite_res = await db.execute(
        select(OrganizationInvite).where(OrganizationInvite.token == join_in.invite_token)
    )
    invite = invite_res.scalar_one_or_none()
    if not invite:
        raise HTTPException(status_code=403, detail="Invalid invite token.")

    now = datetime.now(timezone.utc)
    if invite.used_at is not None or invite.expires_at <= now:
        raise HTTPException(status_code=403, detail="Invite token expired or already used.")

    user_email_hash = sensitive_lookup_hash(current_user.email)
    if invite.invited_email_lookup_hash != user_email_hash:
        raise HTTPException(status_code=403, detail="Invite is not valid for this user.")

    result = await db.execute(select(Organization).where(Organization.id == invite.organization_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="The invite organization does not exist.")

    old_org = current_user.organization_id
    current_user.organization_id = invite.organization_id
    invite.used_at = now
    invite.used_by_id = current_user.id
    db.add(current_user)
    db.add(invite)

    await log_audit_event(
        db=db,
        action_type="ORGANIZATION_JOINED",
        entity_type="Organization",
        actor_id=current_user.id,
        organization_id=org.id,
        entity_id=org.id,
        details={"previous_org_id": old_org},
    )

    await db.commit()
    return org


@router.post("/{organization_id}/invites")
async def create_organization_invite(
    organization_id: str,
    invite_in: OrganizationInviteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    if current_user.organization_id != organization_id:
        raise HTTPException(status_code=403, detail="Cannot issue invites for another organization.")

    invite = OrganizationInvite(
        organization_id=organization_id,
        invited_email_lookup_hash=sensitive_lookup_hash(invite_in.email),
        token=secrets.token_urlsafe(32),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=max(1, invite_in.expires_in_hours)),
        created_by_id=current_user.id,
    )
    db.add(invite)
    await log_audit_event(
        db=db,
        action_type="ORGANIZATION_INVITE_CREATED",
        entity_type="OrganizationInvite",
        actor_id=current_user.id,
        organization_id=organization_id,
        entity_id=invite.id,
    )
    await db.commit()
    return {"token": invite.token, "expires_at": invite.expires_at}
