from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.dispute import (
    DisputeCreate, DisputeResponse, DisputeResolve,
    DisputeEvidence, DisputeResponseSubmit
)
from app.services import dispute_service
from app.api.deps import get_current_user

router = APIRouter()


@router.post("/", response_model=DisputeResponse, status_code=201)
def create_dispute(
    dispute_data: DisputeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Raise a dispute for a deal."""
    return dispute_service.create_dispute(
        db,
        dispute_data.deal_id,
        current_user,
        dispute_data.reason,
        dispute_data.description,
        dispute_data.evidence_urls
    )


@router.get("/{deal_id}", response_model=Optional[DisputeResponse])
def get_dispute(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get dispute for a deal."""
    return dispute_service.get_dispute(db, deal_id, current_user)


@router.post("/{dispute_id}/evidence", response_model=DisputeResponse)
def add_evidence(
    dispute_id: UUID,
    evidence_data: DisputeEvidence,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add evidence to a dispute."""
    return dispute_service.add_evidence(
        db, dispute_id, current_user, evidence_data.evidence_urls
    )


@router.post("/{dispute_id}/respond", response_model=DisputeResponse)
def respond_to_dispute(
    dispute_id: UUID,
    response_data: DisputeResponseSubmit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Respond to a dispute (other party)."""
    return dispute_service.respond_to_dispute(
        db, dispute_id, current_user, response_data.response, response_data.evidence_urls
    )
