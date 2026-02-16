from typing import Optional, List
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.deal import DealStatus
from app.schemas.deal import (
    DealCreate, DealUpdate, DealResponse, DealListResponse,
    DealInvite, MilestoneCreate, MilestoneResponse, RevisionRequest,
    DealAcceptByToken
)
from app.services import deal_service
from app.api.deps import get_current_user

router = APIRouter()


@router.post("/", response_model=DealResponse, status_code=201)
def create_deal(
    deal_data: DealCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new deal as a client."""
    return deal_service.create_deal(db, deal_data, current_user)


@router.get("/", response_model=List[DealListResponse])
def list_deals(
    status: Optional[DealStatus] = Query(None),
    role: Optional[str] = Query(None, pattern="^(client|freelancer)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all deals for the current user."""
    return deal_service.list_deals(db, current_user, status, role)


@router.get("/by-token/{token}")
def get_deal_by_token(
    token: str,
    db: Session = Depends(get_db)
):
    """Get deal preview by invitation token (public)."""
    deal = deal_service.get_deal_by_token(db, token)
    return {
        "id": str(deal.id),
        "title": deal.title,
        "description": deal.description,
        "amount": float(deal.amount),
        "platform_fee": float(deal.platform_fee) if deal.platform_fee else 0,
        "timeline_start": deal.timeline_start.isoformat() if deal.timeline_start else None,
        "timeline_end": deal.timeline_end.isoformat() if deal.timeline_end else None,
        "max_revisions": deal.max_revisions,
        "status": deal.status.value
    }


@router.post("/accept-by-token", response_model=DealResponse)
def accept_deal_by_token(
    data: DealAcceptByToken,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Accept a deal using invitation token."""
    return deal_service.accept_deal_by_token(db, data.token, current_user)


@router.get("/{deal_id}", response_model=DealResponse)
def get_deal(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get deal details."""
    return deal_service.get_deal(db, deal_id, current_user)


@router.put("/{deal_id}", response_model=DealResponse)
def update_deal(
    deal_id: UUID,
    deal_data: DealUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update a deal (draft status only)."""
    return deal_service.update_deal(db, deal_id, deal_data, current_user)


@router.post("/{deal_id}/invite", response_model=DealResponse)
def invite_freelancer(
    deal_id: UUID,
    invite_data: DealInvite,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Invite a freelancer to the deal."""
    return deal_service.invite_to_deal(
        db, deal_id, invite_data.email, invite_data.phone, current_user
    )


@router.post("/{deal_id}/accept", response_model=DealResponse)
def accept_deal(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Accept a deal invitation (freelancer)."""
    return deal_service.accept_deal(db, deal_id, current_user)


@router.post("/{deal_id}/fund", response_model=DealResponse)
def fund_deal(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark deal as funded after payment (client)."""
    return deal_service.fund_deal(db, deal_id, current_user)


@router.post("/{deal_id}/submit", response_model=DealResponse)
def submit_work(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Submit work for review (freelancer)."""
    return deal_service.submit_work(db, deal_id, current_user)


@router.post("/{deal_id}/approve", response_model=DealResponse)
def approve_work(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Approve work and complete deal (client)."""
    return deal_service.approve_deal(db, deal_id, current_user)


@router.post("/{deal_id}/request-revision", response_model=DealResponse)
def request_revision(
    deal_id: UUID,
    revision_data: RevisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Request revision from freelancer (client)."""
    return deal_service.request_revision(db, deal_id, current_user, revision_data.notes)


@router.post("/{deal_id}/cancel", response_model=DealResponse)
def cancel_deal(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cancel a deal."""
    return deal_service.cancel_deal(db, deal_id, current_user)


@router.post("/{deal_id}/milestones", response_model=MilestoneResponse, status_code=201)
def add_milestone(
    deal_id: UUID,
    milestone_data: MilestoneCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add a milestone to a deal."""
    return deal_service.add_milestone(db, deal_id, milestone_data, current_user)
