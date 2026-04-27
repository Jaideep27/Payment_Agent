"""
Document Service — PDF receipt generation and DocuSign envelope sending.

PDF generation: fpdf2 (pip install fpdf2)
DocuSign: JWT Grant auth with docusign-esign SDK
"""
import base64
import io
import os
import time
from config import settings
from utils.logger import get_logger
from utils.helpers import utc_now_iso

logger = get_logger(__name__)


# ── PDF Receipt ───────────────────────────────────────────────────────────────

def generate_receipt_pdf(
    recipient_name: str,
    account_id: str,
    amount: float,
    transaction_id: str,
) -> bytes:
    """Generate a payment receipt PDF and return raw bytes."""
    try:
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 20)
        pdf.cell(0, 12, "Payment Receipt", ln=True, align="C")
        pdf.ln(4)

        pdf.set_font("Helvetica", "", 11)
        pdf.set_draw_color(100, 100, 100)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(6)

        rows = [
            ("Account ID",      account_id),
            ("Account Holder",  recipient_name),
            ("Amount Paid",     f"Rs. {amount:.2f}"),
            ("Transaction ID",  transaction_id),
            ("Date (UTC)",      utc_now_iso()[:19].replace("T", " ")),
        ]
        for label, value in rows:
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(55, 9, label + ":", ln=False)
            pdf.set_font("Helvetica", "", 11)
            pdf.cell(0, 9, value, ln=True)

        pdf.ln(6)
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(120, 120, 120)
        pdf.multi_cell(0, 5, "This is a system-generated receipt. No signature required.")

        return pdf.output()
    except Exception as exc:
        logger.error("PDF generation failed", error=str(exc))
        return b""


# ── DocuSign ──────────────────────────────────────────────────────────────────

def _get_access_token() -> str:
    """
    DocuSign JWT Grant flow (two steps):
      1. Sign a JWT assertion with the RSA private key.
      2. POST it to DocuSign's token endpoint to receive an access_token.
    The JWT assertion itself is NOT a Bearer token — it is an exchange credential.
    """
    import jwt as pyjwt
    import requests as _requests

    key_raw = settings.DOCUSIGN_PRIVATE_KEY
    private_key = open(key_raw).read() if os.path.isfile(key_raw) else key_raw.replace("\\n", "\n")

    now = int(time.time())
    assertion = pyjwt.encode(
        {
            "iss": settings.DOCUSIGN_INTEGRATION_KEY,
            "sub": settings.DOCUSIGN_USER_ID,
            "aud": settings.DOCUSIGN_AUTH_SERVER,
            "iat": now,
            "exp": now + 3600,
            "scope": "signature impersonation",
        },
        private_key,
        algorithm="RS256",
    )

    token_url = f"https://{settings.DOCUSIGN_AUTH_SERVER}/oauth/token"
    resp = _requests.post(
        token_url,
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
        timeout=15,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DocuSign token exchange failed: {resp.status_code} {resp.text}")

    return resp.json()["access_token"]


def send_payment_agreement(
    recipient_email: str,
    recipient_name: str,
    amount: float,
    account_id: str,
    transaction_id: str = "",
    remaining_balance: float = 0.0,
) -> dict:
    """
    Send a DocuSign envelope with a payment confirmation for e-signature.
    Runs in demo mode (DOCUSIGN_DEMO_MODE=true) by default.
    """
    if settings.DOCUSIGN_DEMO_MODE:
        fake_id = f"DEMO-{account_id}-{int(amount * 100):08d}"
        logger.info("[DocuSign DEMO]", to=recipient_email, amount=amount, envelope_id=fake_id)
        return {
            "success": True,
            "demo": True,
            "envelope_id": fake_id,
            "message": (
                f"[Demo] Payment agreement would be sent to {recipient_email}. "
                f"Envelope: {fake_id}. Set DOCUSIGN_DEMO_MODE=false for live sending."
            ),
        }
    remaining_note = (
        f"Remaining outstanding balance after this payment: Rs. {remaining_balance:.2f}"
        if remaining_balance > 0
        else "This payment clears the full outstanding balance."
    )

    try:
        from docusign_esign import (
            ApiClient, EnvelopesApi, EnvelopeDefinition,
            Document, Signer, SignHere, Tabs, Recipients,
        )

        ts = utc_now_iso()[:10]
        txn_row = f"  <tr><td><b>Transaction ID</b></td><td>{transaction_id}</td></tr>" if transaction_id else ""
        remaining_row = (
            f"  <tr><td><b>Remaining Balance</b></td><td>Rs. {remaining_balance:.2f}</td></tr>"
            if remaining_balance > 0
            else "  <tr><td><b>Remaining Balance</b></td><td>Rs. 0.00 — Fully Paid</td></tr>"
        )
        html = f"""<!DOCTYPE html><html><body style="font-family:Arial;max-width:500px;margin:auto;">
<h2>Payment Authorization Agreement</h2>
<p>Dear {recipient_name},</p>
<p>This document confirms your payment authorization. Please review and sign below.</p>
<table border="1" cellpadding="8" style="border-collapse:collapse;width:100%;margin:16px 0;">
  <tr><td><b>Account ID</b></td><td>{account_id}</td></tr>
  <tr><td><b>Account Holder</b></td><td>{recipient_name}</td></tr>
  <tr><td><b>Amount Paid</b></td><td><b>Rs. {amount:.2f}</b></td></tr>
  {txn_row}
  {remaining_row}
  <tr><td><b>Date</b></td><td>{ts}</td></tr>
</table>
<p>By signing below I confirm I authorised the above payment of Rs. {amount:.2f} on {ts}.</p>
<p>{remaining_note}</p>
<p>Signature: \\Signature1\\</p>
</body></html>"""

        doc_b64 = base64.b64encode(html.encode()).decode()
        doc = Document(document_base64=doc_b64, name="Payment Confirmation",
                       file_extension="html", document_id="1")
        anchor = "\\Signature1\\"
        sign_here = SignHere(anchor_string=anchor, anchor_units="pixels",
                             anchor_y_offset="10", anchor_x_offset="20")
        signer = Signer(email=recipient_email, name=recipient_name,
                        recipient_id="1", routing_order="1",
                        tabs=Tabs(sign_here_tabs=[sign_here]))
        envelope = EnvelopeDefinition(
            email_subject=f"Payment Confirmation Rs.{amount:.2f}",
            documents=[doc],
            recipients=Recipients(signers=[signer]),
            status="sent",
        )

        api_client = ApiClient()
        api_client.host = settings.DOCUSIGN_BASE_URL
        api_client.set_default_header("Authorization", f"Bearer {_get_access_token()}")
        result = EnvelopesApi(api_client).create_envelope(
            settings.DOCUSIGN_ACCOUNT_ID, envelope_definition=envelope
        )
        logger.info("DocuSign envelope sent", envelope_id=result.envelope_id, to=recipient_email)
        return {"success": True, "envelope_id": result.envelope_id}

    except KeyError as exc:
        return {"success": False, "error": f"Missing DocuSign config: {exc}"}
    except Exception as exc:
        logger.error("DocuSign error", error=str(exc))
        return {"success": False, "error": str(exc)}
