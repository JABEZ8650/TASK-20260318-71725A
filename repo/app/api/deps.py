from typing import Optional, List
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.database.session import get_db
from app.database.models import User, Role, Permission, RevokedToken
from pydantic import BaseModel

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)

class TokenPayload(BaseModel):
    sub: Optional[str] = None
    org_id: Optional[str] = None
    jti: Optional[str] = None

async def get_current_user(
    db: AsyncSession = Depends(get_db), token: str = Depends(reusable_oauth2)
) -> User:
    """
    Validates token, extracts context payload (`sub`, `org_id`),
    and bounds the request to the User.
    Eagerly loads caching roles and permissions via `selectinload`.
    """
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (JWTError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
        
    result = await db.execute(
        select(RevokedToken).where(RevokedToken.jti == token_data.jti)
    )
    revoked_token = result.scalar_one_or_none()
    if revoked_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    result = await db.execute(
        select(User)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .where(
            User.id == token_data.sub,
            User.organization_id == token_data.org_id
        )
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
        
    return user

class RequirePermission:
    def __init__(self, required_permission: str):
        self.required_permission = required_permission

    async def __call__(self, current_user: User = Depends(get_current_user)):
        """
        In-request cached RBAC assertion checking against `resource:action` explicit map or `*:*` wildcard.
        """
        user_permissions = set()
        
        for role in current_user.roles:
            for perm in role.permissions:
                user_permissions.add(perm.name)
                
        # Super-Admin Wildcard check
        if "*:*" in user_permissions:
            return current_user
            
        if self.required_permission not in user_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden. Operational permission '{self.required_permission}' is required.",
            )
            
        return current_user
