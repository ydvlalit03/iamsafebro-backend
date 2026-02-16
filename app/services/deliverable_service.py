from datetime import datetime
from typing import Optional, List
from uuid import UUID
import os
import aiofiles
from sqlalchemy.orm import Session
from fastapi import HTTPException, UploadFile

from app.config import settings
from app.models.deliverable import Deliverable
from app.models.deal import Deal, DealStatus
from app.models.user import User


async def save_file(file: UploadFile, deal_id: UUID, user_id: UUID) -> dict:
    """Save uploaded file to local storage or S3."""
    # Create directory structure
    upload_dir = os.path.join(settings.LOCAL_STORAGE_PATH, str(deal_id))
    os.makedirs(upload_dir, exist_ok=True)

    # Generate unique filename
    import secrets
    ext = os.path.splitext(file.filename)[1] if file.filename else ""
    unique_name = f"{secrets.token_hex(16)}{ext}"
    file_path = os.path.join(upload_dir, unique_name)

    # Save file
    content = await file.read()
    async with aiofiles.open(file_path, "wb") as f:
        await f.write(content)

    # Get file size
    file_size = len(content)

    return {
        "file_url": f"/uploads/{deal_id}/{unique_name}",
        "file_name": file.filename or unique_name,
        "file_type": file.content_type,
        "file_size": file_size
    }


async def upload_deliverable(
    db: Session,
    file: UploadFile,
    deal_id: UUID,
    user: User,
    milestone_id: Optional[UUID] = None,
    description: Optional[str] = None
) -> Deliverable:
    """Upload a deliverable for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.freelancer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the freelancer can upload deliverables")

    if deal.status not in [DealStatus.ACTIVE, DealStatus.IN_REVIEW]:
        raise HTTPException(status_code=400, detail="Deal is not in active or review status")

    # Save file
    file_info = await save_file(file, deal_id, user.id)

    # Create deliverable record
    deliverable = Deliverable(
        deal_id=deal_id,
        milestone_id=milestone_id,
        submitted_by=user.id,
        file_url=file_info["file_url"],
        file_name=file_info["file_name"],
        file_type=file_info["file_type"],
        file_size=file_info["file_size"],
        description=description
    )

    db.add(deliverable)
    db.commit()
    db.refresh(deliverable)

    return deliverable


def get_deliverables(db: Session, deal_id: UUID, user: User) -> List[Deliverable]:
    """Get all deliverables for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    from app.models.user import UserRole
    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")

    return db.query(Deliverable).filter(Deliverable.deal_id == deal_id).order_by(Deliverable.created_at.desc()).all()


def approve_deliverable(
    db: Session,
    deliverable_id: UUID,
    user: User,
    approved: bool,
    notes: Optional[str] = None
) -> Deliverable:
    """Approve or reject a deliverable."""
    deliverable = db.query(Deliverable).filter(Deliverable.id == deliverable_id).first()
    if not deliverable:
        raise HTTPException(status_code=404, detail="Deliverable not found")

    deal = deliverable.deal
    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can approve deliverables")

    deliverable.client_approved = approved
    deliverable.client_notes = notes
    deliverable.approved_at = datetime.utcnow() if approved else None

    db.commit()
    db.refresh(deliverable)

    return deliverable
