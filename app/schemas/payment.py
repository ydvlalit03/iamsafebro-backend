from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from app.models.payment import PaymentType, PaymentStatus


class PaymentCreate(BaseModel):
    deal_id: UUID
    amount: Decimal = Field(..., gt=0)


class PaymentResponse(BaseModel):
    id: UUID
    deal_id: UUID
    amount: Decimal
    type: PaymentType
    status: PaymentStatus
    gateway_reference: Optional[str] = None
    gateway_order_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PaymentInitiate(BaseModel):
    deal_id: UUID


class RazorpayPaymentComplete(BaseModel):
    payment_id: UUID
    razorpay_payment_id: str
    razorpay_order_id: str
    razorpay_signature: str


class PaymentWebhook(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class MockPaymentComplete(BaseModel):
    payment_id: UUID
    success: bool = True
