from datetime import datetime, timedelta, timezone
from typing import Any
import hashlib
from fastapi import APIRouter, Depends, Form, HTTPException
from pydantic import BaseModel, EmailStr, field_validator
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import or_

from app.core.security import verify_password, get_password_hash, create_access_token
from app.core.security import sensitive_lookup_hash
from app.core.config import settings
from app.database.session import get_db
from app.database.models import User, Organization, PasswordResetToken, RevokedToken
from app.schemas.user import UserCreate, User as UserSchema, validate_strong_password
from app.schemas.token import Token
from app.services.audit import log_audit_event
from app.api.deps import get_current_user, reusable_oauth2
from app.core.response import safe_response

router = APIRouter()


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_password_complexity(cls, v: str) -> str:
        return validate_strong_password(v)

@router.post("/login", response_model=Token)
async def login(
    db: AsyncSession = Depends(get_db),
    username: str = Form(...),
    password: str = Form(...),
    organization_code: str = Form(...),
) -> Any:
    """
    OAuth2 password grant compatible: form fields username, password, plus organization_code
    to disambiguate the same username across organizations.
    """
    org_code_norm = organization_code.strip()
    org_hint = hashlib.sha256(org_code_norm.lower().encode("utf-8")).hexdigest()[:12]
    username_hash = sensitive_lookup_hash(username)
    result = await db.execute(
        select(User)
        .join(Organization, User.organization_id == Organization.id)
        .where(
            User.username_lookup_hash == username_hash,
            Organization.organization_code == org_code_norm,
        )
    )
    user = result.scalar_one_or_none()
    
    # 1. User doesn't exist
    if not user:
        username_fingerprint = hashlib.sha256(username.strip().lower().encode("utf-8")).hexdigest()[:12]
        await log_audit_event(
            db,
            "LOGIN_FAILED",
            "User",
            actor_id=None,
            details={
                "reason_code": "INVALID_CREDENTIALS",
                "user_hint": username_fingerprint,
                "org_hint": org_hint,
            },
        )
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
    if not verify_password(password, user.hashed_password):
        from app.database.models import FailedLoginAttempt

        failure_record = FailedLoginAttempt(user_id=user.id)
        db.add(failure_record)

        streak = (user.failed_login_attempts or 0) + 1
        user.failed_login_attempts = streak
        if streak >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = datetime.now(timezone.utc) + timedelta(
                minutes=settings.LOCKOUT_DURATION_MINUTES
            )
        db.add(user)

        await log_audit_event(
            db,
            "LOGIN_FAILED",
            "User",
            actor_id=user.id,
            organization_id=user.organization_id,
            details={"reason": "Incorrect password", "consecutive_failures": streak},
        )
        await db.commit()
        raise HTTPException(status_code=400, detail="Incorrect username or password")
        
    # 5. Success — reset consecutive failure streak
    user.locked_until = None
    user.failed_login_attempts = 0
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
    user_result = await db.execute(
        select(User).where(
            or_(
                User.email_lookup_hash == sensitive_lookup_hash(user_in.email),
                (
                    (User.organization_id == user_in.organization_id)
                    & (User.username_lookup_hash == sensitive_lookup_hash(user_in.username))
                ),
            )
        )
    )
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
    await db.flush()
    await log_audit_event(db, "USER_REGISTERED", "User", actor_id=user.id, organization_id=user.organization_id, entity_id=user.id)
    await db.commit()
    return safe_response(user, user)
    
@router.get("/me", response_model=UserSchema)
async def read_users_me(
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Get current user context.
    """
    return safe_response(current_user, current_user)


@router.post("/logout")
async def logout(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    token: str = Depends(reusable_oauth2),
) -> Any:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        jti = payload.get("jti")
        exp = payload.get("exp")
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid token.") from exc

    if not jti or not exp:
        raise HTTPException(status_code=400, detail="Token payload is missing required fields.")

    expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
    revoked = RevokedToken(
        jti=jti,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        expires_at=expires_at,
    )
    db.add(revoked)
    await log_audit_event(
        db,
        "LOGOUT_SUCCESS",
        "Token",
        actor_id=current_user.id,
        organization_id=current_user.organization_id,
        entity_id=jti,
    )
    await db.commit()
    return {"status": "ok"}


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> Any:
    result = await db.execute(
        select(User).where(User.email_lookup_hash == sensitive_lookup_hash(payload.email))
    )
    user = result.scalar_one_or_none()
    if not user:
        return {"status": "accepted"}

    reset_token = PasswordResetToken(
        token=create_access_token(subject=user.id, organization_id=user.organization_id, expires_delta=timedelta(minutes=30)),
        user_id=user.id,
        organization_id=user.organization_id,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    db.add(reset_token)
    await log_audit_event(
        db,
        "PASSWORD_RESET_REQUESTED",
        "User",
        actor_id=user.id,
        organization_id=user.organization_id,
        entity_id=user.id,
    )
    await db.commit()
    return {"status": "accepted"}


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> Any:
    token_res = await db.execute(select(PasswordResetToken).where(PasswordResetToken.token == payload.token))
    reset_token = token_res.scalar_one_or_none()
    if not reset_token:
        raise HTTPException(status_code=400, detail="Invalid token.")

    now = datetime.now(timezone.utc)
    if reset_token.used_at is not None or reset_token.expires_at <= now:
        raise HTTPException(status_code=400, detail="Token expired or already used.")

    user_res = await db.execute(select(User).where(User.id == reset_token.user_id))
    user = user_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.hashed_password = get_password_hash(payload.new_password)
    user.locked_until = None
    user.failed_login_attempts = 0
    reset_token.used_at = now
    db.add(user)
    db.add(reset_token)
    await log_audit_event(
        db,
        "PASSWORD_RESET_COMPLETED",
        "User",
        actor_id=user.id,
        organization_id=user.organization_id,
        entity_id=user.id,
    )
    await db.commit()
    return {"status": "ok"}
