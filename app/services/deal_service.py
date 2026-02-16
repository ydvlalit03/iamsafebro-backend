from datetime import datetime, timedelta
from typing import Optional, List
from uuid import UUID
import secrets
from decimal import Decimal
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.config import settings
from app.models.deal import Deal, Milestone, DealStatus, MilestoneStatus
from app.models.user import User
from app.schemas.deal import DealCreate, DealUpdate, MilestoneCreate

# Auto-release period in days
AUTO_RELEASE_DAYS = 7


def calculate_platform_fee(amount: Decimal) -> Decimal:
    """Calculate platform fee based on deal amount."""
    fee = amount * Decimal(str(settings.PLATFORM_FEE_PERCENT / 100))
    fee = max(fee, Decimal(str(settings.PLATFORM_FEE_MIN)))
    fee = min(fee, Decimal(str(settings.PLATFORM_FEE_MAX)))
    return round(fee, 2)


def generate_invite_link(deal_id: UUID, token: str) -> str:
    """Generate shareable invite link."""
    return f"{settings.FRONTEND_URL}/deals/accept/{token}"


def create_deal(db: Session, deal_data: DealCreate, client: User) -> Deal:
    """Create a new deal as a client."""
    platform_fee = calculate_platform_fee(deal_data.amount)
    invitation_token = secrets.token_urlsafe(32)

    deal = Deal(
        title=deal_data.title,
        description=deal_data.description,
        client_id=client.id,
        amount=deal_data.amount,
        platform_fee=platform_fee,
        scope_document=deal_data.scope_document,
        timeline_start=deal_data.timeline_start,
        timeline_end=deal_data.timeline_end,
        max_revisions=deal_data.max_revisions,
        reference_files=deal_data.reference_files or [],
        status=DealStatus.DRAFT,
        invitation_token=invitation_token,
        client_accepted=datetime.utcnow()
    )

    db.add(deal)
    db.flush()

    # Generate invite link after flush so deal.id is available
    deal.invite_link = generate_invite_link(deal.id, invitation_token)

    # Create milestones if provided
    if deal_data.milestones:
        for idx, m_data in enumerate(deal_data.milestones):
            milestone = Milestone(
                deal_id=deal.id,
                title=m_data.title,
                description=m_data.description,
                amount=m_data.amount,
                due_date=m_data.due_date,
                order_index=m_data.order_index if m_data.order_index else idx
            )
            db.add(milestone)

    db.commit()
    db.refresh(deal)

    return deal


def update_deal(db: Session, deal_id: UUID, deal_data: DealUpdate, user: User) -> Deal:
    """Update a deal (only in draft status)."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this deal")

    if deal.status != DealStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Can only update deals in draft status")

    update_data = deal_data.model_dump(exclude_unset=True)

    # Recalculate platform fee if amount changes
    if "amount" in update_data:
        update_data["platform_fee"] = calculate_platform_fee(update_data["amount"])

    for field, value in update_data.items():
        setattr(deal, field, value)

    db.commit()
    db.refresh(deal)

    return deal


def invite_to_deal(db: Session, deal_id: UUID, email: Optional[str], phone: Optional[str], user: User) -> Deal:
    """Invite a freelancer to a deal by email or phone."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can invite freelancers")

    if deal.status != DealStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Can only invite to deals in draft status")

    # Find freelancer by email or phone
    from app.services.auth_service import get_user_by_email
    freelancer = None

    if email:
        freelancer = get_user_by_email(db, email)
    # TODO: Add phone lookup when phone auth is implemented

    if freelancer:
        if freelancer.id == user.id:
            raise HTTPException(status_code=400, detail="Cannot invite yourself to a deal")
        deal.freelancer_id = freelancer.id

    # Generate new invitation token
    deal.invitation_token = secrets.token_urlsafe(32)
    deal.invite_link = generate_invite_link(deal.id, deal.invitation_token)

    db.commit()
    db.refresh(deal)

    # Send invitation email
    if email:
        try:
            from app.services.email_service import send_deal_invitation
            send_deal_invitation(
                to_email=email,
                deal_title=deal.title,
                client_name=user.full_name or "A client",
                amount=float(deal.amount),
                invite_link=deal.invite_link,
            )
        except Exception:
            pass  # Don't fail the invite if email fails

    return deal


def accept_deal_by_token(db: Session, token: str, user: User) -> Deal:
    """Accept a deal invitation using token."""
    deal = db.query(Deal).filter(Deal.invitation_token == token).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Invalid invitation link")

    if deal.status != DealStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Deal is not available for acceptance")

    if deal.client_id == user.id:
        raise HTTPException(status_code=400, detail="Cannot accept your own deal")

    # Assign freelancer if not already assigned
    if not deal.freelancer_id:
        deal.freelancer_id = user.id
    elif deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="This deal is assigned to another freelancer")

    deal.freelancer_accepted = datetime.utcnow()
    deal.status = DealStatus.PENDING_PAYMENT

    db.commit()
    db.refresh(deal)

    return deal


def accept_deal(db: Session, deal_id: UUID, user: User) -> Deal:
    """Accept a deal invitation (by freelancer)."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to accept this deal")

    if deal.status != DealStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Deal is not in draft status")

    deal.freelancer_accepted = datetime.utcnow()
    deal.status = DealStatus.PENDING_PAYMENT

    db.commit()
    db.refresh(deal)

    return deal


def fund_deal(db: Session, deal_id: UUID, user: User) -> Deal:
    """Mark deal as funded (called after payment success)."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can fund the deal")

    if deal.status != DealStatus.PENDING_PAYMENT:
        raise HTTPException(status_code=400, detail="Deal is not pending payment")

    deal.status = DealStatus.ACTIVE

    db.commit()
    db.refresh(deal)

    return deal


def submit_work(db: Session, deal_id: UUID, user: User) -> Deal:
    """Submit work for review with auto-release timer."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the freelancer can submit work")

    if deal.status != DealStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Deal is not in active status")

    # Set submission time and auto-release deadline
    now = datetime.utcnow()
    deal.work_submitted_at = now
    deal.auto_release_at = now + timedelta(days=AUTO_RELEASE_DAYS)
    deal.status = DealStatus.IN_REVIEW
    deal.revision_notes = None  # Clear any previous revision notes

    db.commit()
    db.refresh(deal)

    return deal


def approve_deal(db: Session, deal_id: UUID, user: User) -> Deal:
    """Approve work and release payment."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can approve")

    if deal.status != DealStatus.IN_REVIEW:
        raise HTTPException(status_code=400, detail="Deal is not in review status")

    deal.status = DealStatus.COMPLETED
    deal.auto_release_at = None  # Clear auto-release since manually approved

    db.commit()
    db.refresh(deal)

    return deal


def request_revision(db: Session, deal_id: UUID, user: User, notes: str) -> Deal:
    """Request revision from freelancer."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can request revisions")

    if deal.status != DealStatus.IN_REVIEW:
        raise HTTPException(status_code=400, detail="Deal is not in review status")

    # Check revision limit
    if deal.revisions_used >= deal.max_revisions:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum revisions ({deal.max_revisions}) reached. Please approve or raise a dispute."
        )

    # Increment revision count
    deal.revisions_used += 1
    deal.revision_notes = notes
    deal.work_submitted_at = None
    deal.auto_release_at = None
    deal.status = DealStatus.ACTIVE

    db.commit()
    db.refresh(deal)

    return deal


def cancel_deal(db: Session, deal_id: UUID, user: User) -> Deal:
    """Cancel a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id and deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this deal")

    # Can only cancel in certain statuses
    cancellable_statuses = [DealStatus.DRAFT, DealStatus.PENDING_PAYMENT]
    if deal.status not in cancellable_statuses:
        raise HTTPException(
            status_code=400,
            detail="Cannot cancel deal in current status. Raise a dispute instead."
        )

    deal.status = DealStatus.CANCELLED

    db.commit()
    db.refresh(deal)

    return deal


def raise_dispute(db: Session, deal_id: UUID, user: User) -> Deal:
    """Move deal to disputed status."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id and deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    disputable_statuses = [DealStatus.ACTIVE, DealStatus.IN_REVIEW]
    if deal.status not in disputable_statuses:
        raise HTTPException(status_code=400, detail="Cannot dispute deal in current status")

    deal.status = DealStatus.DISPUTED
    deal.auto_release_at = None  # Stop auto-release on dispute

    db.commit()
    db.refresh(deal)

    return deal


def check_auto_release(db: Session) -> List[Deal]:
    """Check for deals that should auto-release. Called by background task."""
    now = datetime.utcnow()
    deals_to_release = db.query(Deal).filter(
        Deal.status == DealStatus.IN_REVIEW,
        Deal.auto_release_at <= now
    ).all()

    released_deals = []
    for deal in deals_to_release:
        deal.status = DealStatus.COMPLETED
        released_deals.append(deal)

    if released_deals:
        db.commit()

    return released_deals


def get_deal(db: Session, deal_id: UUID, user: User) -> Deal:
    """Get deal details."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Check authorization (client, freelancer, or admin)
    from app.models.user import UserRole
    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized to view this deal")

    return deal


def get_deal_by_token(db: Session, token: str) -> Deal:
    """Get deal by invitation token (public access for accepting)."""
    deal = db.query(Deal).filter(Deal.invitation_token == token).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Invalid invitation")
    return deal


def list_deals(
    db: Session,
    user: User,
    status_filter: Optional[DealStatus] = None,
    role_filter: Optional[str] = None
) -> List[Deal]:
    """List deals for a user."""
    from app.models.user import UserRole

    query = db.query(Deal)

    if user.role != UserRole.ADMIN:
        if role_filter == "client":
            query = query.filter(Deal.client_id == user.id)
        elif role_filter == "freelancer":
            query = query.filter(Deal.freelancer_id == user.id)
        else:
            query = query.filter(
                (Deal.client_id == user.id) | (Deal.freelancer_id == user.id)
            )

    if status_filter:
        query = query.filter(Deal.status == status_filter)

    return query.order_by(Deal.created_at.desc()).all()


def add_milestone(db: Session, deal_id: UUID, milestone_data: MilestoneCreate, user: User) -> Milestone:
    """Add a milestone to a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can add milestones")

    if deal.status != DealStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Can only add milestones to draft deals")

    milestone = Milestone(
        deal_id=deal.id,
        title=milestone_data.title,
        description=milestone_data.description,
        amount=milestone_data.amount,
        due_date=milestone_data.due_date,
        order_index=milestone_data.order_index
    )

    db.add(milestone)
    db.commit()
    db.refresh(milestone)

    return milestone
