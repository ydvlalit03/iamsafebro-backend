import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Enum as SQLEnum, ForeignKey, Numeric, Text, Integer, Date
from sqlalchemy.dialects.postgresql import UUID, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class DealStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_PAYMENT = "pending_payment"
    ACTIVE = "active"
    IN_REVIEW = "in_review"
    COMPLETED = "completed"
    DISPUTED = "disputed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class MilestoneStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"


class Deal(Base):
    __tablename__ = "deals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    client_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    freelancer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    amount = Column(Numeric(12, 2), nullable=False)
    platform_fee = Column(Numeric(12, 2), nullable=True)

    status = Column(SQLEnum(DealStatus), default=DealStatus.DRAFT, nullable=False)

    scope_document = Column(JSON, nullable=True)

    timeline_start = Column(Date, nullable=True)
    timeline_end = Column(Date, nullable=True)

    # Revision tracking
    max_revisions = Column(Integer, default=2, nullable=False)
    revisions_used = Column(Integer, default=0, nullable=False)

    # Reference files from client
    reference_files = Column(JSON, default=list, nullable=False)

    # Work submission tracking for auto-release
    work_submitted_at = Column(DateTime, nullable=True)
    auto_release_at = Column(DateTime, nullable=True)  # 7 days after submission
    revision_notes = Column(Text, nullable=True)

    # Invitation tracking
    invitation_token = Column(String(100), unique=True, nullable=True)
    invite_link = Column(String(255), nullable=True)  # Shareable invite link
    client_accepted = Column(DateTime, nullable=True)
    freelancer_accepted = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    client = relationship("User", foreign_keys=[client_id], back_populates="deals_as_client")
    freelancer = relationship("User", foreign_keys=[freelancer_id], back_populates="deals_as_freelancer")
    milestones = relationship("Milestone", back_populates="deal", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="deal", cascade="all, delete-orphan")
    deliverables = relationship("Deliverable", back_populates="deal", cascade="all, delete-orphan")
    disputes = relationship("Dispute", back_populates="deal", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="deal", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="deal", cascade="all, delete-orphan", order_by="Message.created_at")

    def __repr__(self):
        return f"<Deal {self.title}>"


class Milestone(Base):
    __tablename__ = "milestones"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("deals.id"), nullable=False)

    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    amount = Column(Numeric(12, 2), nullable=False)
    due_date = Column(Date, nullable=True)

    status = Column(SQLEnum(MilestoneStatus), default=MilestoneStatus.PENDING, nullable=False)
    order_index = Column(Integer, default=0, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    deal = relationship("Deal", back_populates="milestones")
    deliverables = relationship("Deliverable", back_populates="milestone")

    def __repr__(self):
        return f"<Milestone {self.title}>"
