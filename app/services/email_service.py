import logging
from app.config import settings

logger = logging.getLogger(__name__)


def send_deal_invitation(
    to_email: str,
    deal_title: str,
    client_name: str,
    amount: float,
    invite_link: str,
) -> bool:
    """Send a deal invitation email via Resend."""
    if not settings.RESEND_API_KEY:
        logger.warning("RESEND_API_KEY not configured, skipping email send")
        return False

    import resend
    resend.api_key = settings.RESEND_API_KEY

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
    </head>
    <body style="margin:0;padding:0;background-color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
      <div style="max-width:560px;margin:0 auto;padding:40px 20px;">
        <div style="background:white;border-radius:16px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,0.1);">
          <!-- Header -->
          <div style="background:linear-gradient(135deg,#844AFF,#6425e0);padding:32px;text-align:center;">
            <h1 style="margin:0;color:white;font-size:24px;font-weight:700;">IamSafeBro</h1>
            <p style="margin:8px 0 0;color:rgba(255,255,255,0.85);font-size:14px;">Trusted Escrow Platform</p>
          </div>

          <!-- Content -->
          <div style="padding:32px;">
            <h2 style="margin:0 0 8px;font-size:20px;color:#111827;">You've been invited to a deal</h2>
            <p style="margin:0 0 24px;color:#6b7280;font-size:15px;">
              <strong style="color:#111827;">{client_name}</strong> wants to work with you on IamSafeBro.
            </p>

            <!-- Deal Card -->
            <div style="background:#f8fafc;border:1px solid #e5e7eb;border-radius:12px;padding:20px;margin-bottom:24px;">
              <p style="margin:0 0 4px;font-size:13px;color:#6b7280;text-transform:uppercase;letter-spacing:0.5px;">Deal</p>
              <p style="margin:0 0 16px;font-size:17px;font-weight:600;color:#111827;">{deal_title}</p>
              <p style="margin:0 0 4px;font-size:13px;color:#6b7280;text-transform:uppercase;letter-spacing:0.5px;">Amount</p>
              <p style="margin:0;font-size:24px;font-weight:700;color:#844AFF;">&#8377;{amount:,.0f}</p>
            </div>

            <a href="{invite_link}" style="display:block;background:#844AFF;color:white;text-decoration:none;text-align:center;padding:14px 24px;border-radius:10px;font-weight:600;font-size:15px;">
              View &amp; Accept Deal
            </a>

            <p style="margin:24px 0 0;font-size:13px;color:#9ca3af;text-align:center;">
              Your payment is protected by IamSafeBro's escrow system.<br>
              You'll only start work after the client funds the deal.
            </p>
          </div>

          <!-- Footer -->
          <div style="padding:20px 32px;background:#f8fafc;border-top:1px solid #e5e7eb;text-align:center;">
            <p style="margin:0;font-size:12px;color:#9ca3af;">
              &copy; IamSafeBro &middot; Trusted Escrow Platform
            </p>
          </div>
        </div>
      </div>
    </body>
    </html>
    """

    try:
        resend.Emails.send({
            "from": settings.FROM_EMAIL,
            "to": [to_email],
            "subject": f"You're invited to a deal: {deal_title}",
            "html": html,
        })
        logger.info(f"Invitation email sent to {to_email} for deal '{deal_title}'")
        return True
    except Exception as e:
        logger.error(f"Failed to send invitation email to {to_email}: {e}")
        return False
