from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class OrganizationBase(BaseModel):
    name: str
    organization_code: str

class OrganizationCreate(OrganizationBase):
    pass

class OrganizationInDBBase(OrganizationBase):
    id: str
    created_at: datetime
    
    model_config = {"from_attributes": True}

class Organization(OrganizationInDBBase):
    pass


class OrganizationCreateResult(BaseModel):
    """Returned after creating a tenant; includes a fresh JWT scoped to the new organization."""

    organization: Organization
    access_token: str
    token_type: str = "bearer"


class OrganizationInviteCreate(BaseModel):
    email: str
    expires_in_hours: int = 48


class OrganizationJoinRequest(BaseModel):
    invite_token: str
