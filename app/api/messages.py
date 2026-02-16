from uuid import UUID
from fastapi import APIRouter, Depends, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.message import MessageCreate, MessageResponse, MessageListResponse
from app.services import message_service
from app.services.deliverable_service import save_file
from app.api.deps import get_current_user

router = APIRouter()


@router.get("/deals/{deal_id}", response_model=MessageListResponse)
def get_deal_messages(
    deal_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get messages for a deal."""
    messages, total, unread_count = message_service.get_deal_messages(
        db, deal_id, current_user, limit, offset
    )

    # Build response with sender names
    message_responses = []
    for msg in messages:
        sender_name = msg.sender.full_name if msg.sender else None
        sender_role = msg.sender.role.value if msg.sender else None
        message_responses.append(MessageResponse(
            id=msg.id,
            deal_id=msg.deal_id,
            sender_id=msg.sender_id,
            sender_name=sender_name,
            sender_role=sender_role,
            content=msg.content,
            message_type=msg.message_type or 'text',
            attachment_url=msg.attachment_url,
            attachment_name=msg.attachment_name,
            is_read=msg.is_read,
            created_at=msg.created_at
        ))

    return MessageListResponse(
        messages=message_responses,
        total=total,
        unread_count=unread_count
    )


@router.post("/deals/{deal_id}", response_model=MessageResponse, status_code=201)
def send_message(
    deal_id: UUID,
    message_data: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Send a message in a deal conversation."""
    message = message_service.send_message(db, deal_id, current_user, message_data)

    return MessageResponse(
        id=message.id,
        deal_id=message.deal_id,
        sender_id=message.sender_id,
        sender_name=current_user.full_name,
        sender_role=current_user.role.value,
        content=message.content,
        message_type=message.message_type or 'text',
        attachment_url=message.attachment_url,
        attachment_name=message.attachment_name,
        is_read=message.is_read,
        created_at=message.created_at
    )


@router.post("/deals/{deal_id}/read")
def mark_messages_as_read(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark all messages in a deal as read."""
    count = message_service.mark_messages_as_read(db, deal_id, current_user)
    return {"marked_read": count}


@router.get("/unread")
def get_unread_counts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get unread message counts for the current user."""
    return message_service.get_unread_count_for_user(db, current_user)


@router.post("/deals/{deal_id}/upload")
async def upload_chat_file(
    deal_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Upload a file for chat (images, documents, audio)."""
    from app.models.deal import Deal
    from app.models.user import UserRole

    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != current_user.id and deal.freelancer_id != current_user.id and current_user.role != UserRole.ADMIN:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Not authorized")

    # Validate file type
    allowed_types = [
        'image/jpeg', 'image/png', 'image/gif', 'image/webp',
        'application/pdf', 'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'text/plain', 'application/zip',
        'audio/webm', 'audio/ogg', 'audio/mpeg', 'audio/mp4', 'audio/wav',
    ]

    if file.content_type and file.content_type not in allowed_types:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=f"File type {file.content_type} not allowed")

    result = await save_file(file, deal_id, current_user.id)
    return result
