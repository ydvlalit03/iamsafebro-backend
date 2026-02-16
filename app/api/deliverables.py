from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.deliverable import DeliverableResponse, AIReviewResponse, DeliverableApproval
from app.services import deliverable_service
from app.services.ai_review_service import ai_review_service
from app.api.deps import get_current_user

router = APIRouter()


@router.post("/upload", response_model=DeliverableResponse, status_code=201)
async def upload_deliverable(
    file: UploadFile = File(...),
    deal_id: UUID = Form(...),
    milestone_id: Optional[UUID] = Form(None),
    description: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Upload a deliverable file."""
    return await deliverable_service.upload_deliverable(
        db, file, deal_id, current_user, milestone_id, description
    )


@router.get("/{deal_id}", response_model=List[DeliverableResponse])
def list_deliverables(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all deliverables for a deal."""
    return deliverable_service.get_deliverables(db, deal_id, current_user)


@router.post("/{deliverable_id}/ai-review", response_model=AIReviewResponse)
async def request_ai_review(
    deliverable_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Request AI review for a deliverable."""
    return await ai_review_service.review_deliverable(db, deliverable_id, current_user)


@router.post("/{deliverable_id}/approve", response_model=DeliverableResponse)
def approve_deliverable(
    deliverable_id: UUID,
    approval_data: DeliverableApproval,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Approve or reject a deliverable."""
    return deliverable_service.approve_deliverable(
        db, deliverable_id, current_user, approval_data.approved, approval_data.notes
    )
