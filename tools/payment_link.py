"""
Demo payment link generator.
Produces a mock URL referencing the account and amount.
This is a DEMO tool — no real money moves. Primary payment flow uses card + process_payment API.
"""
import hashlib
import time
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# In production this would be your real payment gateway URL
_DEMO_BASE = "https://demo-pay.example.com/pay"


def generate_payment_link(account_id: str, amount: float, session_token: str | None = None) -> dict:
    """
    Generate a demo payment link for the given account and amount.

    Returns:
        {
            "success": True,
            "url": str,
            "token": str,     # short reference token
            "demo": True,
            "message": str
        }
    """
    raw = f"{account_id}:{amount:.2f}:{int(time.time())}"
    token = hashlib.sha256(raw.encode()).hexdigest()[:12].upper()
    url = f"{_DEMO_BASE}?account={account_id}&amount={amount:.2f}&token={token}"

    logger.info("Payment link generated (demo)", account_id=account_id,
                amount=amount, token=token)
    return {
        "success": True,
        "url": url,
        "token": token,
        "demo": True,
        "message": (
            f"[Demo] Payment link: {url}\n"
            f"Token: {token}\n"
            "Note: This is a demo link — no real transaction will occur. "
            "Primary payment is via card collection."
        ),
    }
