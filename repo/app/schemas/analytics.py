from pydantic import BaseModel
from typing import Dict

class WorkflowAnalytics(BaseModel):
    total: int
    by_status: Dict[str, int]

class TaskAnalytics(BaseModel):
    total: int
    by_status: Dict[str, int]
    sla_breach_count: int

class UserAnalytics(BaseModel):
    total_active_seats: int
    recently_active_seats: int
    
class AttachmentAnalytics(BaseModel):
    total_files: int
    total_bytes: int

class DashboardSummaryResponse(BaseModel):
    organization_id: str
    workflows: WorkflowAnalytics
    tasks: TaskAnalytics
    avg_task_resolution_hours: float
    users: UserAnalytics
    attachments: AttachmentAnalytics
