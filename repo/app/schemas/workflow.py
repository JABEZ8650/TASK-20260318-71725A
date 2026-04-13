from pydantic import BaseModel
from typing import Dict, Any, Optional

class WorkflowTemplateCreate(BaseModel):
    name: str
    definition: Dict[str, Any]

class WorkflowTemplateResponse(WorkflowTemplateCreate):
    id: str
    organization_id: str

    model_config = {"from_attributes": True}

class WorkflowInstanceCreate(BaseModel):
    template_id: str
    business_number: str
    payload: Dict[str, Any] = {}

class WorkflowInstanceResponse(BaseModel):
    id: str
    template_id: str
    organization_id: str
    creator_id: str
    business_number: str
    status: str
    current_node_id: str
    payload: Dict[str, Any]

    model_config = {"from_attributes": True}

class ResolveTaskRequest(BaseModel):
    action: str # "approve" or "reject" (usually maps to "on_approve" or "on_reject" transitions defined in the node)
    comment: Optional[str] = None
