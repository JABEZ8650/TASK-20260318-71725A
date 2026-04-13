from datetime import datetime, timedelta, timezone
from typing import Any, Union
import uuid
import hashlib

import bcrypt
from jose import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def create_access_token(
    subject: Union[str, Any],
    organization_id: Union[str, Any],
    expires_delta: timedelta = None
) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    
    # Strict structure enforcing user ID and tenant boundaries
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "org_id": str(organization_id),
        "jti": str(uuid.uuid4()),
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def _get_fernet() -> Fernet:
    return Fernet(settings.DATA_ENCRYPTION_KEY.encode("utf-8"))


def encrypt_sensitive_value(raw_value: str) -> str:
    if not raw_value:
        return raw_value
    return _get_fernet().encrypt(raw_value.encode("utf-8")).decode("utf-8")


def decrypt_sensitive_value(ciphertext: str) -> str:
    if not ciphertext:
        return ciphertext
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        # Backward compatibility for legacy plaintext records.
        return ciphertext


def sensitive_lookup_hash(raw_value: str) -> str:
    return hashlib.sha256(
        f"{settings.SECRET_KEY}:{raw_value}".encode("utf-8")
    ).hexdigest()
