"""
Email service — sends transactional emails via SMTP.
Set EMAIL_DEMO_MODE=true (default) to simulate without real credentials.

Required env vars for live mode:
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, EMAIL_FROM
"""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


def send_email(
    to_address: str,
    subject: str,
    body_html: str,
    attachments: list[tuple[str, bytes]] | None = None,  # [(filename, content), ...]
) -> dict:
    """
    Send an HTML email.

    Returns:
        {"success": True, "demo": bool}   on success
        {"success": False, "error": str}  on failure
    """
    if settings.EMAIL_DEMO_MODE:
        logger.info("[Email DEMO] Would send", to=to_address, subject=subject)
        return {
            "success": True,
            "demo": True,
            "message": f"[Demo] Email would be sent to {to_address} — Subject: {subject}",
        }

    try:
        msg = MIMEMultipart("mixed")
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_address
        msg["Subject"] = subject
        msg.attach(MIMEText(body_html, "html"))

        if attachments:
            for filename, content in attachments:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(content)
                encoders.encode_base64(part)
                part.add_header("Content-Disposition", f'attachment; filename="{filename}"')
                msg.attach(part)

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.EMAIL_FROM, to_address, msg.as_string())

        logger.info("Email sent", to=to_address, subject=subject)
        return {"success": True, "demo": False}

    except Exception as exc:
        logger.error("Email send failed", to=to_address, error=str(exc))
        return {"success": False, "error": str(exc)}


def send_payment_link_email(
    to_address: str,
    recipient_name: str,
    account_id: str,
    amount: float,
    payment_url: str,
) -> dict:
    """Send an email containing a secure Pay Now button. Expires in 30 minutes."""
    subject = f"Action Required: Complete Your Payment of Rs.{amount:.2f}"
    body = f"""
    <html><body style="font-family:Arial,sans-serif;color:#333;max-width:500px;margin:auto;padding:20px;">
    <h2 style="color:#1e293b;">Complete Your Payment</h2>
    <p>Dear {recipient_name},</p>
    <p style="margin:12px 0;">Your outstanding payment is ready to be processed. Please review the
    details below and click <strong>Pay Now</strong> to complete.</p>
    <table style="border-collapse:collapse;width:100%;margin:16px 0;">
      <tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">Account ID</td>
          <td style="padding:10px 12px;border:1px solid #e2e8f0;">{account_id}</td></tr>
      <tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">Amount Due</td>
          <td style="padding:10px 12px;border:1px solid #e2e8f0;font-size:18px;color:#16a34a;font-weight:bold;">Rs.{amount:.2f}</td></tr>
    </table>
    <div style="text-align:center;margin:28px 0;">
      <a href="{payment_url}"
         style="background:#2563eb;color:white;padding:16px 40px;border-radius:8px;
                text-decoration:none;font-size:16px;font-weight:bold;display:inline-block;">
        Pay Now Rs.{amount:.2f}
      </a>
    </div>
    <p style="color:#94a3b8;font-size:12px;text-align:center;">
      This link expires in 30 minutes. Do not share it with anyone.
    </p>
    <p style="color:#94a3b8;font-size:11px;text-align:center;margin-top:8px;">
      A DocuSign confirmation and receipt will be sent automatically after payment.
    </p>
    </body></html>
    """
    return send_email(to_address, subject, body)


def send_payment_receipt(
    to_address: str,
    recipient_name: str,
    account_id: str,
    amount: float,
    transaction_id: str,
    remaining_balance: float = 0.0,
) -> dict:
    """Send a detailed receipt showing amount paid, remaining balance, and transaction ID."""
    subject = f"Payment Confirmed Rs.{amount:.2f} — {transaction_id}"
    if remaining_balance > 0:
        remaining_row = (
            f'<tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">'
            f'Remaining Balance</td>'
            f'<td style="padding:10px 12px;border:1px solid #e2e8f0;color:#dc2626;font-weight:bold;">'
            f'Rs.{remaining_balance:.2f} outstanding</td></tr>'
        )
    else:
        remaining_row = (
            f'<tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">'
            f'Remaining Balance</td>'
            f'<td style="padding:10px 12px;border:1px solid #e2e8f0;color:#16a34a;font-weight:bold;">'
            f'Rs.0.00 — Fully Paid</td></tr>'
        )
    body = f"""
    <html><body style="font-family:Arial,sans-serif;color:#333;max-width:500px;margin:auto;padding:20px;">
    <h2 style="color:#16a34a;">Payment Confirmed</h2>
    <p>Dear {recipient_name},</p>
    <p style="margin:12px 0;">Your payment has been processed successfully. Here is your receipt.</p>
    <table style="border-collapse:collapse;width:100%;margin:16px 0;">
      <tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">Account ID</td>
          <td style="padding:10px 12px;border:1px solid #e2e8f0;">{account_id}</td></tr>
      <tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">Amount Paid</td>
          <td style="padding:10px 12px;border:1px solid #e2e8f0;color:#16a34a;font-size:18px;font-weight:bold;">Rs.{amount:.2f}</td></tr>
      {remaining_row}
      <tr><td style="padding:10px 12px;border:1px solid #e2e8f0;font-weight:bold;background:#f8fafc;">Transaction ID</td>
          <td style="padding:10px 12px;border:1px solid #e2e8f0;font-family:monospace;font-size:12px;">{transaction_id}</td></tr>
    </table>
    <p style="color:#475569;font-size:13px;">
      A DocuSign payment authorization has been sent separately for your records.
    </p>
    <p style="margin-top:16px;color:#94a3b8;font-size:11px;">
      This is an automated message. Please do not reply.
    </p>
    </body></html>
    """
    return send_email(to_address, subject, body)
