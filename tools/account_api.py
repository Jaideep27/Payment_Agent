"""HTTP wrapper for POST /api/lookup-account."""
import requests
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


def lookup_account(account_id: str) -> dict:
    """
    Call the account lookup API.

    Returns full API response dict on success:
        {"account_id", "full_name", "dob", "aadhaar_last4", "pincode", "balance"}
    Returns error dict on failure:
        {"error": str, "message": str}
    """
    try:
        resp = requests.post(
            f"{settings.API_BASE_URL}/api/lookup-account",
            json={"account_id": account_id},
            timeout=settings.API_TIMEOUT_SECS,
        )
        data = resp.json()
        if resp.status_code == 200:
            logger.info("lookup_account success", account_id=account_id,
                        balance=data.get("balance"))
        else:
            logger.info("lookup_account not found", account_id=account_id,
                        status=resp.status_code)
        return data
    except requests.Timeout:
        logger.error("lookup_account timeout", account_id=account_id)
        return {"error": "timeout", "message": "Account service timed out. Please try again."}
    except requests.RequestException as exc:
        logger.error("lookup_account network error", error=str(exc))
        return {"error": "network_error", "message": "Could not reach the account service."}
