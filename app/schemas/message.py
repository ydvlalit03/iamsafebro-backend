from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    message_type: str = 'text'
    attachment_url: Optional[str] = None
    attachment_name: Optional[str] = None


class MessageResponse(BaseModel):
    id: UUID
    deal_id: UUID
    sender_id: UUID
    sender_name: Optional[str] = None
    sender_role: Optional[str] = None
    content: str
    message_type: str = 'text'
    attachment_url: Optional[str]
    attachment_name: Optional[str]
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class MessageListResponse(BaseModel):
    messages: list[MessageResponse]
    total: int
    unread_count: int
