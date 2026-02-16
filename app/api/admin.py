from typing import List, Optional
from uuid import UUID
from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.user import User, UserRole
from app.models.deal import Deal, DealStatus
from app.models.payment import Payment, PaymentType, PaymentStatus
from app.models.dispute import Dispute, DisputeStatus
from app.models.message import Message
from app.schemas.user import UserResponse
from app.schemas.deal import DealResponse
from app.schemas.dispute import DisputeResponse, DisputeResolve
from app.services import dispute_service, payment_service
from app.api.deps import get_admin_user

router = APIRouter()


@router.get("/deals", response_model=List[DealResponse])
def list_all_deals(
    status: Optional[DealStatus] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """List all deals (admin only)."""
    query = db.query(Deal)
    if status:
        query = query.filter(Deal.status == status)
    return query.order_by(Deal.created_at.desc()).all()


@router.get("/disputes", response_model=List[DisputeResponse])
def list_all_disputes(
    status: Optional[DisputeStatus] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """List all disputes (admin only)."""
    return dispute_service.list_all_disputes(db, admin_user, status)


@router.post("/disputes/{dispute_id}/resolve", response_model=DisputeResponse)
def resolve_dispute(
    dispute_id: UUID,
    resolution_data: DisputeResolve,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """Resolve a dispute (admin only)."""
    return dispute_service.resolve_dispute(
        db,
        dispute_id,
        admin_user,
        resolution_data.resolution_type,
        resolution_data.resolution_notes,
        resolution_data.release_amount,
        resolution_data.refund_amount
    )


@router.get("/conversations")
def list_all_conversations(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """List all deal conversations with message stats (admin only)."""
    conversations = (
        db.query(
            Deal.id,
            Deal.title,
            Deal.status,
            Deal.client_id,
            Deal.freelancer_id,
            func.count(Message.id).label("message_count"),
            func.max(Message.created_at).label("last_message_at"),
        )
        .join(Message, Message.deal_id == Deal.id)
        .group_by(Deal.id)
        .order_by(func.max(Message.created_at).desc())
        .all()
    )

    results = []
    for conv in conversations:
        client = db.query(User).filter(User.id == conv.client_id).first()
        freelancer = db.query(User).filter(User.id == conv.freelancer_id).first() if conv.freelancer_id else None
        results.append({
            "deal_id": str(conv.id),
            "deal_title": conv.title,
            "deal_status": conv.status.value,
            "client_name": client.full_name if client else None,
            "freelancer_name": freelancer.full_name if freelancer else None,
            "message_count": conv.message_count,
            "last_message_at": conv.last_message_at.isoformat() if conv.last_message_at else None,
        })

    return results


@router.get("/users", response_model=List[UserResponse])
def list_all_users(
    role: Optional[UserRole] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """List all users (admin only)."""
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    return query.order_by(User.created_at.desc()).all()


@router.get("/analytics")
def get_analytics(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """Get platform analytics (admin only)."""
    # User stats
    total_users = db.query(func.count(User.id)).scalar()
    users_by_role = db.query(User.role, func.count(User.id)).group_by(User.role).all()

    # Deal stats
    total_deals = db.query(func.count(Deal.id)).scalar()
    deals_by_status = db.query(Deal.status, func.count(Deal.id)).group_by(Deal.status).all()
    total_deal_value = db.query(func.sum(Deal.amount)).filter(Deal.status == DealStatus.COMPLETED).scalar() or 0

    # Payment stats
    total_escrow = db.query(func.sum(Payment.amount)).filter(
        Payment.type == PaymentType.ESCROW_DEPOSIT,
        Payment.status == PaymentStatus.COMPLETED
    ).scalar() or 0

    total_released = db.query(func.sum(Payment.amount)).filter(
        Payment.type == PaymentType.RELEASE,
        Payment.status == PaymentStatus.COMPLETED
    ).scalar() or 0

    platform_fees_collected = db.query(func.sum(Payment.amount)).filter(
        Payment.type == PaymentType.PLATFORM_FEE,
        Payment.status == PaymentStatus.COMPLETED
    ).scalar() or 0

    # Dispute stats
    total_disputes = db.query(func.count(Dispute.id)).scalar()
    open_disputes = db.query(func.count(Dispute.id)).filter(
        Dispute.status.in_([DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW])
    ).scalar()

    return {
        "users": {
            "total": total_users,
            "by_role": {role.value: count for role, count in users_by_role}
        },
        "deals": {
            "total": total_deals,
            "by_status": {status.value: count for status, count in deals_by_status},
            "total_completed_value": float(total_deal_value)
        },
        "payments": {
            "total_escrow_deposits": float(total_escrow),
            "total_released": float(total_released),
            "platform_fees_collected": float(platform_fees_collected)
        },
        "disputes": {
            "total": total_disputes,
            "open": open_disputes
        }
    }


@router.post("/deals/{deal_id}/refund")
def admin_refund(
    deal_id: UUID,
    amount: Decimal,
    notes: str = "",
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """Process refund for a deal (admin only)."""
    return payment_service.process_refund(db, deal_id, amount, admin_user, notes)
