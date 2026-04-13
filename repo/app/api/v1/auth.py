from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.security import verify_password, get_password_hash, create_access_token
from app.core.config import settings
from app.database.session import get_db
from app.database.models import User, Organization
from app.schemas.user import UserCreate, User as UserSchema
from app.schemas.token import Token
from app.services.audit import log_audit_event
from app.api.deps import get_current_user

router = APIRouter()

@router.post("/login", response_model=Token)
async def login(
    db: AsyncSession = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    """
    OAuth2 compatible token login, get an access token for future requests.
    Validates against lockouts and increments failed attempts.
    """
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()
    
    # Audit log the attempt immediately (independent of success/fail, actor_id might be None if user doesn't exist)
    actor_id = user.id if user else None
    
    # 1. User doesn't exist
    if not user:
        await log_audit_event(db, "LOGIN_FAILED", "User", actor_id=None, details={"reason": "User not found", "username": form_data.username})
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    
    # 2. Check Lockout
    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        await log_audit_event(db, "LOGIN_BLOCKED", "User", actor_id=user.id, organization_id=user.organization_id, details={"reason": "Account locked due to brute force protection"})
        raise HTTPException(status_code=403, detail="Account locked. Try again later.")

    # 3. Check Active Status
    if not user.is_active:
        await log_audit_event(db, "LOGIN_FAILED", "User", actor_id=user.id, organization_id=user.organization_id, details={"reason": "Inactive account"})
        raise HTTPException(status_code=400, detail="Inactive user")

    # 4. Verify password
    if not verify_password(form_data.password, user.hashed_password):
        from app.database.models import FailedLoginAttempt
        from sqlalchemy import func
        
        failure_record = FailedLoginAttempt(user_id=user.id)
        db.add(failure_record)
        await db.flush()
        
        # Check strict 10-minute trailing window
        ten_mins_ago = datetime.now(timezone.utc) - timedelta(minutes=10)
        res = await db.execute(
             select(func.count(FailedLoginAttempt.id)).where(
                  FailedLoginAttempt.user_id == user.id,
                  FailedLoginAttempt.timestamp >= ten_mins_ago
             )
        )
        recent_failures = res.scalar() or 0
        
        if recent_failures >= 5: # Limit strictly from Prompt
            user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=30)
            db.add(user)
            
        await log_audit_event(db, "LOGIN_FAILED", "User", actor_id=user.id, organization_id=user.organization_id, details={"reason": "Incorrect password", "failed_attempts": recent_failures})
        await db.commit()
        raise HTTPException(status_code=400, detail="Incorrect username or password")
        
    # 5. Success
    user.locked_until = None
    # We implicitly preserve failed_login_attempts in the table but ignore them functionally since they outdate after 10m
    db.add(user)
    await log_audit_event(db, "LOGIN_SUCCESS", "User", actor_id=user.id, organization_id=user.organization_id)
    await db.commit()
    
    access_token = create_access_token(
        subject=user.id, organization_id=user.organization_id
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
    }

@router.post("/register", response_model=UserSchema)
async def register(
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    Open registration requiring an Organization ID bounds mapping.
    """
    # Verify organization exists
    org_result = await db.execute(select(Organization).where(Organization.id == user_in.organization_id))
    org = org_result.scalar_one_or_none()
    if not org:
        raise HTTPException(
            status_code=404,
            detail="The organization with this id does not exist in the system.",
        )

    # Verify user doesn't already exist
    from sqlalchemy import or_
    user_result = await db.execute(select(User).where(
        or_(User.email == user_in.email, User.username == user_in.username)
    ))
    existing_user = user_result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="The user with this username or email already exists in the system.",
        )
        
    user = User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        organization_id=user_in.organization_id,
        is_active=True,
        # Default initialization mapping for roles can be handled elsewhere or conditionally
    )
    db.add(user)
    await db.commit()
    await log_audit_event(db, "USER_REGISTERED", "User", actor_id=user.id, organization_id=user.organization_id, entity_id=user.id)
    return user
    
@router.get("/me", response_model=UserSchema)
async def read_users_me(
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Get current user context.
    """
    return current_user
