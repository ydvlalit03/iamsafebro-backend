from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.payment import PaymentResponse, PaymentInitiate, RazorpayPaymentComplete
from app.services import payment_service
from app.api.deps import get_current_user

router = APIRouter()


@router.post("/initiate")
def initiate_payment(
    payment_data: PaymentInitiate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Initiate escrow payment for a deal. Returns Razorpay order details."""
    return payment_service.initiate_escrow_payment(db, payment_data.deal_id, current_user)


@router.post("/complete")
def complete_payment(
    completion_data: RazorpayPaymentComplete,
    db: Session = Depends(get_db),
):
    """Complete payment after Razorpay checkout success."""
    return payment_service.complete_escrow_payment(
        db,
        completion_data.payment_id,
        gateway_payment_id=completion_data.razorpay_payment_id,
        gateway_order_id=completion_data.razorpay_order_id,
        gateway_signature=completion_data.razorpay_signature,
    )


@router.post("/webhook")
async def payment_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Razorpay webhook endpoint.
    Verifies signature and processes payment events.
    """
    body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")

    gateway = payment_service.RazorpayGateway()
    if not gateway.verify_webhook_signature(body.decode(), signature):
        return {"status": "invalid_signature"}

    import json
    webhook_data = json.loads(body)
    event = webhook_data.get("event")

    if event == "payment.captured":
        payment_entity = webhook_data.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = payment_entity.get("order_id")
        # Log webhook receipt
        return {"status": "captured", "order_id": order_id}

    return {"status": "received", "event": event}


@router.get("/{deal_id}/history", response_model=List[PaymentResponse])
def get_payment_history(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get payment history for a deal."""
    return payment_service.get_payment_history(db, deal_id, current_user)


@router.post("/{deal_id}/release", response_model=PaymentResponse)
def release_payment(
    deal_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Release payment to freelancer (after approval)."""
    return payment_service.release_payment(db, deal_id, current_user)
