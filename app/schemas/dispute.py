from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from app.models.dispute import DisputeStatus, ResolutionType


class DisputeCreate(BaseModel):
    deal_id: UUID
    reason: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=10)
    evidence_urls: List[str] = []


class DisputeEvidence(BaseModel):
    evidence_urls: List[str]


class DisputeResponse(BaseModel):
    id: UUID
    deal_id: UUID
    raised_by: UUID

    reason: str
    description: str
    evidence_urls: List[str]

    status: DisputeStatus

    resolution_type: Optional[ResolutionType]
    resolution_notes: Optional[str]
    resolved_by: Optional[UUID]
    release_amount: Optional[Decimal]
    refund_amount: Optional[Decimal]

    response: Optional[str]
    response_evidence_urls: List[str]
    responded_at: Optional[datetime]

    created_at: datetime
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


class DisputeResponseSubmit(BaseModel):
    response: str = Field(..., min_length=10)
    evidence_urls: List[str] = []


class DisputeResolve(BaseModel):
    resolution_type: ResolutionType
    resolution_notes: str
    release_amount: Optional[Decimal] = None  # For partial release
    refund_amount: Optional[Decimal] = None  # For partial refund
