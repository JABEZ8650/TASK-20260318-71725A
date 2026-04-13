from pydantic import BaseModel
from datetime import datetime

class AttachmentResponse(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    organization_id: str
    uploader_id: str
    business_type: str
    business_id: str
    timestamp: datetime
    
    # Explicitly omitting `storage_path` block frontend from physical mappings
    
    model_config = {"from_attributes": True}
