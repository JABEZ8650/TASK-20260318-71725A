from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.database.session import get_db
from app.database.models import User, Role, Permission, UserRole
from app.schemas.rbac import RoleCreate, RoleResponse, PermissionCreate, PermissionResponse, AssignRoleRequest
from app.api.deps import get_current_user, RequirePermission
from app.services.audit import log_audit_event

router = APIRouter()

@router.post("/permissions", response_model=PermissionResponse)
async def create_permission(
    perm_in: PermissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("*:*")) # Only Global SuperAdmins can create new permission constants
) -> Any:
    result = await db.execute(select(Permission).where(Permission.name == perm_in.name))
    if result.scalar_one_or_none():
         raise HTTPException(status_code=400, detail="Permission already exists.")
         
    perm = Permission(name=perm_in.name, description=perm_in.description)
    db.add(perm)
    await db.commit()
    
    await log_audit_event(
        db, "PERMISSION_CREATED", "Permission", actor_id=current_user.id, 
        organization_id=current_user.organization_id, entity_id=perm.id, details={"name": perm.name}
    )
    return perm

@router.post("/roles", response_model=RoleResponse)
async def create_role(
    role_in: RoleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("rbac:roles_write")) 
) -> Any:
    """
    Organization Admins create custom roles bounded to their organization_id
    """
    result = await db.execute(select(Role).where(
        Role.name == role_in.name, Role.organization_id == current_user.organization_id
    ))
    if result.scalar_one_or_none():
         raise HTTPException(status_code=400, detail="Role name already exists in this organization.")
         
    role = Role(name=role_in.name, description=role_in.description, organization_id=current_user.organization_id)
    db.add(role)
    await db.commit()
    
    await log_audit_event(
        db, "ROLE_CREATED", "Role", actor_id=current_user.id, 
        organization_id=current_user.organization_id, entity_id=role.id, details={"name": role.name}
    )
    return role

@router.post("/roles/{role_id}/permissions/{permission_id}", response_model=RoleResponse)
async def map_permission_to_role(
    role_id: str,
    permission_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("rbac:roles_write"))
) -> Any:
    result = await db.execute(select(Role).options(selectinload(Role.permissions)).where(
        Role.id == role_id, Role.organization_id == current_user.organization_id
    ))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found in your organization")
        
    perm_result = await db.execute(select(Permission).where(Permission.id == permission_id))
    permission = perm_result.scalar_one_or_none()
    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")
        
    if permission not in role.permissions:
        role.permissions.append(permission)
        db.add(role)
        await db.commit()
        await db.refresh(role)
        
        await log_audit_event(
            db, "ROLE_PERMISSION_MAPPED", "Role", actor_id=current_user.id, 
            organization_id=current_user.organization_id, entity_id=role.id, 
            details={"permission_name": permission.name}
        )
        
    return role

@router.post("/users/{user_id}/roles", status_code=status.HTTP_200_OK)
async def assign_role_to_user(
    user_id: str,
    assign_req: AssignRoleRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RequirePermission("rbac:users_write"))
) -> Any:
    target_user_res = await db.execute(select(User).where(
        User.id == user_id, User.organization_id == current_user.organization_id
    ))
    target_user = target_user_res.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found in your organization")
        
    role_res = await db.execute(select(Role).where(
        Role.id == assign_req.role_id, Role.organization_id == current_user.organization_id
    ))
    role = role_res.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found in your organization")
        
    user_role_res = await db.execute(select(UserRole).where(
        UserRole.user_id == target_user.id, UserRole.role_id == role.id
    ))
    if user_role_res.scalar_one_or_none():
         raise HTTPException(status_code=400, detail="User already possesses this role.")
         
    ur = UserRole(user_id=target_user.id, role_id=role.id, organization_id=current_user.organization_id)
    db.add(ur)
    await db.commit()
    
    await log_audit_event(
            db, "USER_ROLE_ASSIGNED", "User", actor_id=current_user.id, 
            organization_id=current_user.organization_id, entity_id=target_user.id, 
            details={"role_name": role.name, "role_id": role.id}
    )
    
    return {"status": "assigned", "user_id": target_user.id, "role": role.name}
