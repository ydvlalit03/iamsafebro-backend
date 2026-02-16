from datetime import datetime
from typing import Optional, List
from uuid import UUID
from decimal import Decimal
import hmac
import hashlib
import logging
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.config import settings
from app.models.payment import Payment, PaymentType, PaymentStatus
from app.models.deal import Deal, DealStatus
from app.models.user import User
from app.services.deal_service import calculate_platform_fee

logger = logging.getLogger(__name__)


class RazorpayGateway:
    """Real Razorpay payment gateway."""

    def __init__(self):
        if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
            import razorpay
            self.client = razorpay.Client(
                auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
            )
            self.enabled = True
        else:
            self.client = None
            self.enabled = False
            logger.warning("Razorpay credentials not configured, using mock mode")

    def create_order(self, amount: Decimal, deal_id: str) -> dict:
        """Create a Razorpay order."""
        amount_paise = int(amount * 100)

        if self.enabled:
            order = self.client.order.create({
                "amount": amount_paise,
                "currency": "INR",
                "receipt": deal_id,
                "payment_capture": 1,
            })
            return order

        # Mock fallback
        import secrets
        return {
            "id": f"order_{secrets.token_hex(8)}",
            "amount": amount_paise,
            "currency": "INR",
            "receipt": deal_id,
            "status": "created",
        }

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        """Verify Razorpay payment signature using HMAC SHA256."""
        if self.enabled:
            try:
                self.client.utility.verify_payment_signature({
                    "razorpay_order_id": order_id,
                    "razorpay_payment_id": payment_id,
                    "razorpay_signature": signature,
                })
                return True
            except Exception:
                return False

        # Mock always passes
        return True

    def verify_webhook_signature(self, body: str, signature: str) -> bool:
        """Verify Razorpay webhook signature."""
        if not settings.RAZORPAY_WEBHOOK_SECRET:
            return True

        expected = hmac.new(
            settings.RAZORPAY_WEBHOOK_SECRET.encode(),
            body.encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


def initiate_escrow_payment(db: Session, deal_id: UUID, user: User) -> dict:
    """Initiate escrow deposit for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can fund the deal")

    if deal.status != DealStatus.PENDING_PAYMENT:
        raise HTTPException(status_code=400, detail="Deal is not pending payment")

    # Check for existing pending payment
    existing = db.query(Payment).filter(
        Payment.deal_id == deal_id,
        Payment.type == PaymentType.ESCROW_DEPOSIT,
        Payment.status == PaymentStatus.PENDING,
    ).first()

    if existing:
        return {
            "payment_id": str(existing.id),
            "order_id": existing.gateway_order_id,
            "amount": float(existing.amount),
            "currency": "INR",
            "razorpay_key_id": settings.RAZORPAY_KEY_ID,
        }

    # Total amount = deal amount + platform fee
    total_amount = deal.amount + deal.platform_fee

    # Create gateway order
    gateway = RazorpayGateway()
    order = gateway.create_order(total_amount, str(deal.id))

    # Create payment record
    payment = Payment(
        deal_id=deal.id,
        amount=total_amount,
        type=PaymentType.ESCROW_DEPOSIT,
        status=PaymentStatus.PENDING,
        gateway_order_id=order["id"],
    )

    db.add(payment)
    db.commit()
    db.refresh(payment)

    return {
        "payment_id": str(payment.id),
        "order_id": order["id"],
        "amount": float(total_amount),
        "currency": "INR",
        "razorpay_key_id": settings.RAZORPAY_KEY_ID,
    }


def complete_escrow_payment(
    db: Session,
    payment_id: UUID,
    gateway_payment_id: Optional[str] = None,
    gateway_order_id: Optional[str] = None,
    gateway_signature: Optional[str] = None,
) -> Payment:
    """Complete escrow payment after gateway confirmation."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.status != PaymentStatus.PENDING:
        raise HTTPException(status_code=400, detail="Payment is not pending")

    # Verify signature
    gateway = RazorpayGateway()
    if gateway_payment_id and gateway_signature:
        order_id = gateway_order_id or payment.gateway_order_id
        if not gateway.verify_signature(order_id, gateway_payment_id, gateway_signature):
            payment.status = PaymentStatus.FAILED
            db.commit()
            raise HTTPException(status_code=400, detail="Payment verification failed")

        payment.gateway_payment_id = gateway_payment_id
        payment.gateway_signature = gateway_signature

    # Mark payment as completed
    payment.status = PaymentStatus.COMPLETED

    # Update deal status
    deal = payment.deal
    deal.status = DealStatus.ACTIVE

    # Create platform fee record
    fee_payment = Payment(
        deal_id=deal.id,
        amount=deal.platform_fee,
        type=PaymentType.PLATFORM_FEE,
        status=PaymentStatus.COMPLETED,
        notes="Platform fee collected from escrow deposit",
    )
    db.add(fee_payment)

    db.commit()
    db.refresh(payment)

    return payment


def release_payment(db: Session, deal_id: UUID, user: User) -> Payment:
    """Release escrow to freelancer after approval."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    if deal.client_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client can release payment")

    if deal.status != DealStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Deal must be completed to release payment")

    # Check if already released
    existing_release = db.query(Payment).filter(
        Payment.deal_id == deal_id,
        Payment.type == PaymentType.RELEASE,
        Payment.status == PaymentStatus.COMPLETED,
    ).first()

    if existing_release:
        raise HTTPException(status_code=400, detail="Payment already released")

    # Create release payment
    payment = Payment(
        deal_id=deal.id,
        amount=deal.amount,
        type=PaymentType.RELEASE,
        status=PaymentStatus.COMPLETED,
        notes=f"Released to freelancer {deal.freelancer_id}",
    )

    db.add(payment)
    db.commit()
    db.refresh(payment)

    return payment


def process_refund(
    db: Session,
    deal_id: UUID,
    amount: Decimal,
    admin_user: User,
    notes: str = "",
) -> Payment:
    """Process refund to client (admin only)."""
    from app.models.user import UserRole

    if admin_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")

    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Create refund payment
    payment = Payment(
        deal_id=deal.id,
        amount=amount,
        type=PaymentType.REFUND,
        status=PaymentStatus.COMPLETED,
        notes=notes or f"Refund to client {deal.client_id}",
    )

    # Update deal status
    if amount >= deal.amount:
        deal.status = DealStatus.REFUNDED

    db.add(payment)
    db.commit()
    db.refresh(payment)

    return payment


def get_payment_history(db: Session, deal_id: UUID, user: User) -> List[Payment]:
    """Get payment history for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    from app.models.user import UserRole
    if deal.client_id != user.id and deal.freelancer_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")

    return (
        db.query(Payment)
        .filter(Payment.deal_id == deal_id)
        .order_by(Payment.created_at.desc())
        .all()
    )
