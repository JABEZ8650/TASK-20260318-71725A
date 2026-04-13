from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class OrganizationBase(BaseModel):
    name: str

class OrganizationCreate(OrganizationBase):
    pass

class OrganizationInDBBase(OrganizationBase):
    id: str
    created_at: datetime
    
    model_config = {"from_attributes": True}

class Organization(OrganizationInDBBase):
    pass
