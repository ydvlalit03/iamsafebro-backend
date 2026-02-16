from typing import Optional
from uuid import UUID
from enum import Enum


class NotificationType(str, Enum):
    DEAL_CREATED = "deal_created"
    DEAL_INVITED = "deal_invited"
    DEAL_ACCEPTED = "deal_accepted"
    DEAL_FUNDED = "deal_funded"
    WORK_SUBMITTED = "work_submitted"
    WORK_APPROVED = "work_approved"
    REVISION_REQUESTED = "revision_requested"
    PAYMENT_RELEASED = "payment_released"
    DISPUTE_RAISED = "dispute_raised"
    DISPUTE_RESPONDED = "dispute_responded"
    DISPUTE_RESOLVED = "dispute_resolved"


class NotificationService:
    """
    Notification service for sending emails, SMS, and in-app notifications.
    Currently a stub for future implementation.
    """

    async def send_notification(
        self,
        user_id: UUID,
        notification_type: NotificationType,
        data: dict,
        email: bool = True,
        sms: bool = False,
        in_app: bool = True
    ) -> None:
        """Send notification to user via configured channels."""
        # TODO: Implement actual notification sending
        print(f"[NOTIFICATION] User {user_id}: {notification_type.value}")
        print(f"  Data: {data}")
        print(f"  Channels: email={email}, sms={sms}, in_app={in_app}")

    async def send_deal_invitation(self, deal_id: UUID, freelancer_id: UUID, invitation_token: str) -> None:
        """Send deal invitation to freelancer."""
        await self.send_notification(
            user_id=freelancer_id,
            notification_type=NotificationType.DEAL_INVITED,
            data={
                "deal_id": str(deal_id),
                "invitation_token": invitation_token,
                "action_url": f"/deals/{deal_id}/accept"
            }
        )

    async def send_deal_funded(self, deal_id: UUID, freelancer_id: UUID) -> None:
        """Notify freelancer that deal has been funded."""
        await self.send_notification(
            user_id=freelancer_id,
            notification_type=NotificationType.DEAL_FUNDED,
            data={
                "deal_id": str(deal_id),
                "message": "The client has funded the escrow. You can start working!"
            }
        )

    async def send_work_submitted(self, deal_id: UUID, client_id: UUID) -> None:
        """Notify client that work has been submitted."""
        await self.send_notification(
            user_id=client_id,
            notification_type=NotificationType.WORK_SUBMITTED,
            data={
                "deal_id": str(deal_id),
                "message": "The freelancer has submitted work for review."
            }
        )

    async def send_payment_released(self, deal_id: UUID, freelancer_id: UUID, amount: float) -> None:
        """Notify freelancer that payment has been released."""
        await self.send_notification(
            user_id=freelancer_id,
            notification_type=NotificationType.PAYMENT_RELEASED,
            data={
                "deal_id": str(deal_id),
                "amount": amount,
                "message": f"Payment of ₹{amount} has been released to your account."
            }
        )

    async def send_dispute_notification(
        self,
        dispute_id: UUID,
        deal_id: UUID,
        recipient_id: UUID,
        notification_type: NotificationType
    ) -> None:
        """Send dispute-related notification."""
        await self.send_notification(
            user_id=recipient_id,
            notification_type=notification_type,
            data={
                "dispute_id": str(dispute_id),
                "deal_id": str(deal_id)
            },
            sms=True  # Disputes are critical, send SMS too
        )


notification_service = NotificationService()
