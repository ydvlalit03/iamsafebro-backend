from typing import List, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.message import Message
from app.models.deal import Deal
from app.models.user import User, UserRole
from app.schemas.message import MessageCreate, MessageResponse


def get_deal_messages(
    db: Session,
    deal_id: UUID,
    user: User,
    limit: int = 50,
    offset: int = 0
) -> tuple[List[Message], int, int]:
    """Get messages for a deal with pagination."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Check authorization
    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized to view messages")

    # Get total count
    total = db.query(Message).filter(Message.deal_id == deal_id).count()

    # Get unread count for current user
    unread_count = db.query(Message).filter(
        Message.deal_id == deal_id,
        Message.sender_id != user.id,
        Message.is_read == False
    ).count()

    # Get messages with pagination (newest first for loading, but we'll reverse for display)
    messages = db.query(Message).filter(
        Message.deal_id == deal_id
    ).order_by(
        Message.created_at.desc()
    ).offset(offset).limit(limit).all()

    # Reverse to show oldest first in the result
    messages.reverse()

    return messages, total, unread_count


def send_message(
    db: Session,
    deal_id: UUID,
    user: User,
    message_data: MessageCreate
) -> Message:
    """Send a message in a deal conversation."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Check authorization - only client, freelancer, and admin can send messages
    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized to send messages")

    # Create message
    message = Message(
        deal_id=deal_id,
        sender_id=user.id,
        content=message_data.content,
        message_type=message_data.message_type,
        attachment_url=message_data.attachment_url,
        attachment_name=message_data.attachment_name
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def mark_messages_as_read(
    db: Session,
    deal_id: UUID,
    user: User
) -> int:
    """Mark all unread messages in a deal as read for the current user."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Check authorization
    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Mark messages from the other party as read
    updated = db.query(Message).filter(
        Message.deal_id == deal_id,
        Message.sender_id != user.id,
        Message.is_read == False
    ).update({"is_read": True})

    db.commit()

    return updated


def get_unread_count_for_user(db: Session, user: User) -> dict:
    """Get unread message count per deal for a user."""
    # Get all deals where user is client or freelancer
    deals = db.query(Deal).filter(
        (Deal.client_id == user.id) | (Deal.freelancer_id == user.id)
    ).all()

    unread_counts = {}
    total_unread = 0

    for deal in deals:
        count = db.query(Message).filter(
            Message.deal_id == deal.id,
            Message.sender_id != user.id,
            Message.is_read == False
        ).count()
        if count > 0:
            unread_counts[str(deal.id)] = count
            total_unread += count

    return {
        "total": total_unread,
        "by_deal": unread_counts
    }
