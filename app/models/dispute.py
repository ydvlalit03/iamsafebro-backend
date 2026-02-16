import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Enum as SQLEnum, ForeignKey, Text, Numeric
from sqlalchemy.dialects.postgresql import UUID, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class DisputeStatus(str, enum.Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class ResolutionType(str, enum.Enum):
    FULL_RELEASE = "full_release"
    PARTIAL_RELEASE = "partial_release"
    FULL_REFUND = "full_refund"
    PARTIAL_REFUND = "partial_refund"


class Dispute(Base):
    __tablename__ = "disputes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("deals.id"), nullable=False)
    raised_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    reason = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    evidence_urls = Column(JSON, default=list, nullable=False)

    status = Column(SQLEnum(DisputeStatus), default=DisputeStatus.OPEN, nullable=False)

    # Resolution
    resolution_type = Column(SQLEnum(ResolutionType), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    resolved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # For partial releases/refunds
    release_amount = Column(Numeric(12, 2), nullable=True)
    refund_amount = Column(Numeric(12, 2), nullable=True)

    # Response from other party
    response = Column(Text, nullable=True)
    response_evidence_urls = Column(JSON, default=list, nullable=False)
    responded_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    deal = relationship("Deal", back_populates="disputes")
    raiser = relationship("User", foreign_keys=[raised_by], back_populates="disputes_raised")
    resolver = relationship("User", foreign_keys=[resolved_by], back_populates="disputes_resolved")

    def __repr__(self):
        return f"<Dispute {self.reason}>"
