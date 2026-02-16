import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Boolean, Integer, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Deliverable(Base):
    __tablename__ = "deliverables"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deal_id = Column(UUID(as_uuid=True), ForeignKey("deals.id"), nullable=False)
    milestone_id = Column(UUID(as_uuid=True), ForeignKey("milestones.id"), nullable=True)
    submitted_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    file_url = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(100), nullable=True)
    file_size = Column(Integer, nullable=True)  # Size in bytes

    description = Column(Text, nullable=True)

    # AI Review
    ai_review_score = Column(Integer, nullable=True)  # 0-100
    ai_review_notes = Column(Text, nullable=True)
    ai_reviewed_at = Column(DateTime, nullable=True)

    # Client approval
    client_approved = Column(Boolean, nullable=True)
    client_notes = Column(Text, nullable=True)
    approved_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    deal = relationship("Deal", back_populates="deliverables")
    milestone = relationship("Milestone", back_populates="deliverables")
    submitter = relationship("User", back_populates="deliverables")

    def __repr__(self):
        return f"<Deliverable {self.file_name}>"
