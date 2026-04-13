from pydantic import BaseModel
from typing import Optional, List
from typing import Literal

class PermissionBase(BaseModel):
    name: str # format: `resource:action`
    description: Optional[str] = None

class PermissionCreate(PermissionBase):
    pass

class PermissionResponse(PermissionBase):
    id: str

    model_config = {"from_attributes": True}

class RoleBase(BaseModel):
    name: Literal["administrator", "reviewer", "general_user", "auditor"]
    description: Optional[str] = None

class RoleCreate(RoleBase):
    pass

class RoleResponse(RoleBase):
    id: str
    organization_id: str
    permissions: List[PermissionResponse] = []

    model_config = {"from_attributes": True}

class AssignRoleRequest(BaseModel):
    role_id: str
