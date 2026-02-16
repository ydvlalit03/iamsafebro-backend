from datetime import datetime
from typing import Optional, List
from uuid import UUID
from decimal import Decimal
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.dispute import Dispute, DisputeStatus, ResolutionType
from app.models.deal import Deal, DealStatus
from app.models.user import User, UserRole
from app.services.deal_service import raise_dispute as set_deal_disputed


def create_dispute(
    db: Session,
    deal_id: UUID,
    user: User,
    reason: str,
    description: str,
    evidence_urls: List[str] = []
) -> Dispute:
    """Create a new dispute for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id and deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to dispute this deal")

    # Check if dispute already exists
    existing = db.query(Dispute).filter(
        Dispute.deal_id == deal_id,
        Dispute.status.in_([DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW])
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="An active dispute already exists for this deal")

    # Update deal status to disputed
    disputable_statuses = [DealStatus.ACTIVE, DealStatus.IN_REVIEW]
    if deal.status not in disputable_statuses:
        raise HTTPException(status_code=400, detail="Cannot dispute deal in current status")

    deal.status = DealStatus.DISPUTED

    # Create dispute
    dispute = Dispute(
        deal_id=deal_id,
        raised_by=user.id,
        reason=reason,
        description=description,
        evidence_urls=evidence_urls,
        status=DisputeStatus.OPEN
    )

    db.add(dispute)
    db.commit()
    db.refresh(dispute)

    return dispute


def get_dispute(db: Session, deal_id: UUID, user: User) -> Optional[Dispute]:
    """Get dispute for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")

    return db.query(Dispute).filter(Dispute.deal_id == deal_id).order_by(Dispute.created_at.desc()).first()


def add_evidence(
    db: Session,
    dispute_id: UUID,
    user: User,
    evidence_urls: List[str]
) -> Dispute:
    """Add evidence to a dispute."""
    dispute = db.query(Dispute).filter(Dispute.id == dispute_id).first()
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found")

    if dispute.raised_by != user.id:
        raise HTTPException(status_code=403, detail="Only the dispute raiser can add evidence")

    if dispute.status not in [DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW]:
        raise HTTPException(status_code=400, detail="Cannot add evidence to resolved dispute")

    # Append new evidence
    current_evidence = dispute.evidence_urls or []
    dispute.evidence_urls = current_evidence + evidence_urls

    db.commit()
    db.refresh(dispute)

    return dispute


def respond_to_dispute(
    db: Session,
    dispute_id: UUID,
    user: User,
    response: str,
    evidence_urls: List[str] = []
) -> Dispute:
    """Respond to a dispute (by the other party)."""
    dispute = db.query(Dispute).filter(Dispute.id == dispute_id).first()
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found")

    deal = dispute.deal

    # Determine who can respond (the other party)
    if dispute.raised_by == deal.client_id:
        responder_id = deal.freelancer_id
    else:
        responder_id = deal.client_id

    if user.id != responder_id:
        raise HTTPException(status_code=403, detail="Only the other party can respond")

    if dispute.status not in [DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW]:
        raise HTTPException(status_code=400, detail="Cannot respond to resolved dispute")

    dispute.response = response
    dispute.response_evidence_urls = evidence_urls
    dispute.responded_at = datetime.utcnow()
    dispute.status = DisputeStatus.UNDER_REVIEW

    db.commit()
    db.refresh(dispute)

    return dispute


def resolve_dispute(
    db: Session,
    dispute_id: UUID,
    admin_user: User,
    resolution_type: ResolutionType,
    resolution_notes: str,
    release_amount: Optional[Decimal] = None,
    refund_amount: Optional[Decimal] = None
) -> Dispute:
    """Resolve a dispute (admin only)."""
    if admin_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")

    dispute = db.query(Dispute).filter(Dispute.id == dispute_id).first()
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found")

    if dispute.status == DisputeStatus.RESOLVED:
        raise HTTPException(status_code=400, detail="Dispute already resolved")

    deal = dispute.deal

    # Validate amounts for partial resolutions
    if resolution_type == ResolutionType.PARTIAL_RELEASE:
        if not release_amount:
            raise HTTPException(status_code=400, detail="Release amount required for partial release")
        if release_amount > deal.amount:
            raise HTTPException(status_code=400, detail="Release amount exceeds deal amount")

    if resolution_type == ResolutionType.PARTIAL_REFUND:
        if not refund_amount:
            raise HTTPException(status_code=400, detail="Refund amount required for partial refund")
        if refund_amount > deal.amount:
            raise HTTPException(status_code=400, detail="Refund amount exceeds deal amount")

    # Update dispute
    dispute.resolution_type = resolution_type
    dispute.resolution_notes = resolution_notes
    dispute.resolved_by = admin_user.id
    dispute.release_amount = release_amount
    dispute.refund_amount = refund_amount
    dispute.status = DisputeStatus.RESOLVED
    dispute.resolved_at = datetime.utcnow()

    # Update deal status based on resolution
    if resolution_type in [ResolutionType.FULL_RELEASE, ResolutionType.PARTIAL_RELEASE]:
        deal.status = DealStatus.COMPLETED
    elif resolution_type in [ResolutionType.FULL_REFUND, ResolutionType.PARTIAL_REFUND]:
        deal.status = DealStatus.REFUNDED

    # Create payment records based on resolution
    from app.services.payment_service import release_payment, process_refund

    if resolution_type == ResolutionType.FULL_RELEASE:
        # Release full amount to freelancer (done automatically when deal is approved)
        pass
    elif resolution_type == ResolutionType.PARTIAL_RELEASE:
        # Partial release + partial refund
        pass  # Payment handling done separately
    elif resolution_type == ResolutionType.FULL_REFUND:
        # Full refund to client
        pass  # Payment handling done separately

    db.commit()
    db.refresh(dispute)

    return dispute


def list_all_disputes(db: Session, admin_user: User, status_filter: Optional[DisputeStatus] = None) -> List[Dispute]:
    """List all disputes (admin only)."""
    if admin_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")

    query = db.query(Dispute)
    if status_filter:
        query = query.filter(Dispute.status == status_filter)

    return query.order_by(Dispute.created_at.desc()).all()
