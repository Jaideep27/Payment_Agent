"""HTTP wrapper for POST /api/process-payment."""
import requests
from config import settings
from utils.logger import get_logger
from utils.helpers import redact_card

logger = get_logger(__name__)


def process_payment(
    account_id: str,
    amount: float,
    cardholder_name: str,
    card_number: str,
    cvv: str,
    expiry_month: int,
    expiry_year: int,
) -> dict:
    """
    Call the process-payment API.

    Returns:
        {"success": True, "transaction_id": str}  on success
        {"success": False, "error_code": str}      on failure
    """
    payload = {
        "account_id": account_id,
        "amount": amount,
        "payment_method": {
            "type": "card",
            "card": {
                "cardholder_name": cardholder_name,
                "card_number": card_number,
                "cvv": cvv,
                "expiry_month": expiry_month,
                "expiry_year": expiry_year,
            },
        },
    }
    try:
        resp = requests.post(
            f"{settings.API_BASE_URL}/api/process-payment",
            json=payload,
            timeout=settings.API_TIMEOUT_SECS,
        )
        result = resp.json()
        logger.info(
            "process_payment response",
            account_id=account_id,
            amount=amount,
            card_last4=redact_card(card_number),
            success=result.get("success"),
            txn=result.get("transaction_id"),
            error_code=result.get("error_code"),
        )
        return result
    except requests.Timeout:
        logger.error("process_payment timeout", account_id=account_id, amount=amount)
        return {"success": False, "error_code": "timeout",
                "message": "Payment service timed out. Please try again."}
    except requests.RequestException as exc:
        logger.error("process_payment network error", error=str(exc))
        return {"success": False, "error_code": "network_error",
                "message": "Could not reach the payment service."}
