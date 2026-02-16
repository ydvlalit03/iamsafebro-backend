from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime, date
from decimal import Decimal
from app.models.deal import DealStatus, MilestoneStatus


class MilestoneCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    amount: Decimal = Field(..., gt=0)
    due_date: Optional[date] = None
    order_index: int = 0


class MilestoneUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    due_date: Optional[date] = None
    status: Optional[MilestoneStatus] = None
    order_index: Optional[int] = None


class MilestoneResponse(BaseModel):
    id: UUID
    deal_id: UUID
    title: str
    description: Optional[str]
    amount: Decimal
    due_date: Optional[date]
    status: MilestoneStatus
    order_index: int
    created_at: datetime

    class Config:
        from_attributes = True


class DealCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    amount: Decimal = Field(..., gt=0)
    freelancer_email: Optional[str] = None
    freelancer_phone: Optional[str] = None  # Alternative invite method
    scope_document: Optional[dict] = None
    timeline_start: Optional[date] = None
    timeline_end: Optional[date] = None
    max_revisions: int = Field(default=2, ge=0, le=10)
    reference_files: List[str] = []  # URLs to reference files
    milestones: Optional[List[MilestoneCreate]] = None

    @field_validator('timeline_start', 'timeline_end', mode='before')
    @classmethod
    def empty_string_to_none(cls, v):
        if v == '' or v is None:
            return None
        return v

    @field_validator('freelancer_email', 'freelancer_phone', mode='before')
    @classmethod
    def empty_str_to_none(cls, v):
        if v == '' or v is None:
            return None
        return v


class DealUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    scope_document: Optional[dict] = None
    timeline_start: Optional[date] = None
    timeline_end: Optional[date] = None
    max_revisions: Optional[int] = Field(None, ge=0, le=10)
    reference_files: Optional[List[str]] = None


class DealInvite(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None


class DealResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str]
    client_id: UUID
    freelancer_id: Optional[UUID]
    amount: Decimal
    platform_fee: Optional[Decimal]
    status: DealStatus
    scope_document: Optional[dict]
    timeline_start: Optional[date]
    timeline_end: Optional[date]
    max_revisions: int
    revisions_used: int
    reference_files: List[str]
    work_submitted_at: Optional[datetime]
    auto_release_at: Optional[datetime]
    revision_notes: Optional[str]
    invitation_token: Optional[str]
    invite_link: Optional[str]
    client_accepted: Optional[datetime]
    freelancer_accepted: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    milestones: List[MilestoneResponse] = []

    class Config:
        from_attributes = True


class DealListResponse(BaseModel):
    id: UUID
    title: str
    amount: Decimal
    status: DealStatus
    client_id: UUID
    freelancer_id: Optional[UUID]
    work_submitted_at: Optional[datetime]
    auto_release_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class RevisionRequest(BaseModel):
    notes: str = Field(..., min_length=1)


class DealAcceptByToken(BaseModel):
    token: str
