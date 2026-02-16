import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Enum as SQLEnum, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class UserRole(str, enum.Enum):
    CLIENT = "client"
    FREELANCER = "freelancer"
    BOTH = "both"
    ADMIN = "admin"


class KYCStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    phone = Column(String(20), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(SQLEnum(UserRole), default=UserRole.BOTH, nullable=False)
    kyc_status = Column(SQLEnum(KYCStatus), default=KYCStatus.PENDING, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    refresh_token = Column(String(500), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    deals_as_client = relationship("Deal", foreign_keys="Deal.client_id", back_populates="client")
    deals_as_freelancer = relationship("Deal", foreign_keys="Deal.freelancer_id", back_populates="freelancer")
    deliverables = relationship("Deliverable", back_populates="submitter")
    disputes_raised = relationship("Dispute", foreign_keys="Dispute.raised_by", back_populates="raiser")
    disputes_resolved = relationship("Dispute", foreign_keys="Dispute.resolved_by", back_populates="resolver")
    reviews_given = relationship("Review", foreign_keys="Review.reviewer_id", back_populates="reviewer")
    reviews_received = relationship("Review", foreign_keys="Review.reviewee_id", back_populates="reviewee")
    messages = relationship("Message", back_populates="sender")

    def __repr__(self):
        return f"<User {self.email}>"
