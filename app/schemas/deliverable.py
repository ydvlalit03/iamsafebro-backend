from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime


class DeliverableCreate(BaseModel):
    deal_id: UUID
    milestone_id: Optional[UUID] = None
    description: Optional[str] = None


class DeliverableResponse(BaseModel):
    id: UUID
    deal_id: UUID
    milestone_id: Optional[UUID]
    submitted_by: UUID
    file_url: str
    file_name: str
    file_type: Optional[str]
    file_size: Optional[int]
    description: Optional[str]
    ai_review_score: Optional[int]
    ai_review_notes: Optional[str]
    ai_reviewed_at: Optional[datetime]
    client_approved: Optional[bool]
    client_notes: Optional[str]
    approved_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class AIReviewResponse(BaseModel):
    deliverable_id: UUID
    score: int
    notes: str
    reviewed_at: datetime


class DeliverableApproval(BaseModel):
    approved: bool
    notes: Optional[str] = None
