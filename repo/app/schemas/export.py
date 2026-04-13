from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from datetime import datetime

class ExportJobCreate(BaseModel):
    entity_type: str
    fields: List[str] = [] # Vertical filtering (specific columns)
    filters: Dict[str, Any] = {} # Horizontal DB filtering 

class ExportJobResponse(BaseModel):
    id: str
    organization_id: str
    creator_id: str
    entity_type: str
    status: str
    created_at: datetime
    completed_at: Optional[datetime] = None
    
    # Intentionally mapping physical `file_path` out of the client response ensuring directory traversal safety remains robust

    model_config = {"from_attributes": True}
