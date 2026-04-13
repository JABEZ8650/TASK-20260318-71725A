from typing import Optional
from pydantic import BaseModel, EmailStr, field_validator
from datetime import datetime
import re

class UserBase(BaseModel):
    username: str
    email: EmailStr
    is_active: Optional[bool] = True
    organization_id: str

def validate_strong_password(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(char.isalpha() for char in v):
         raise ValueError("Password must contain at least one alpha character.")
    if not any(char.isdigit() for char in v):
         raise ValueError("Password must contain at least one numeric character.")
    if not str.isalnum(v.replace("_", "").replace("!", "").replace("@", "").replace("#", "").replace("$", "")):
         pass # Allow common special chars, but base logic mandates alphanumeric combo cleanly
    return v

class UserCreate(UserBase):
    password: str
    
    @field_validator('password')
    @classmethod
    def check_password_complexity(cls, v: str) -> str:
         return validate_strong_password(v)

class UserUpdate(BaseModel):
    password: Optional[str] = None
    is_active: Optional[bool] = None
    
    @field_validator('password')
    @classmethod
    def check_password_complexity(cls, v: Optional[str]) -> Optional[str]:
         if v is not None:
             return validate_strong_password(v)
         return v

class UserInDBBase(UserBase):
    id: str
    failed_login_attempts: int
    locked_until: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

class User(UserInDBBase):
    pass

class UserInDB(UserInDBBase):
    hashed_password: str
