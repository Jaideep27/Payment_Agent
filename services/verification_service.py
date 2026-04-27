"""
Verification Service
====================
Owns the ONLY copy of sensitive account data (DOB, Aadhaar, pincode, full_name).
Data is stored in module-level memory, keyed by session_id.

Security guarantees:
  - No getter exposes raw sensitive fields.
  - verify() performs the comparison internally and returns only pass/fail.
  - Only the balance is ever returned (safe to share after verification).
  - Data is cleared from memory when clear_session() is called.
"""
from config import settings
from models.enums import FactorType
from tools.validator import validate_date_format
from utils.constants import (
    ERR_NO_ACCOUNT, ERR_LOCKED, ERR_VERIFICATION_FAILED, ERR_INVALID_DATE_FORMAT
)
from utils.logger import get_logger

logger = get_logger(__name__)

# Sensitive store — NEVER expose outside this module
_store: dict[str, dict] = {}
# Attempt tracking per session
_attempts: dict[str, int] = {}


def store_account(session_id: str, account_data: dict) -> None:
    """
    Store raw API account data for this session.
    Called once after a successful lookup_account.
    """
    _store[session_id] = {
        "full_name":     account_data["full_name"],
        "dob":           account_data["dob"],
        "aadhaar_last4": account_data["aadhaar_last4"],
        "pincode":       account_data["pincode"],
        "balance":       account_data["balance"],
    }
    _attempts[session_id] = 0
    logger.info("Account data stored", session_id=session_id,
                balance=account_data["balance"])


def verify(
    session_id: str,
    full_name: str,
    factor_type: str,
    factor_value: str,
) -> dict:
    """
    Strictly verify identity. Returns only pass/fail — never raw account data.

    Returns:
        {"success": True,  "balance": float}          on success
        {"success": False, "error": str, "attempts_remaining": int}  on failure
        {"success": False, "error": "locked"}          when locked
    """
    account = _store.get(session_id)
    if not account:
        return {"success": False, "error": ERR_NO_ACCOUNT,
                "message": "No account loaded for this session."}

    current_attempts = _attempts.get(session_id, 0)
    if current_attempts >= settings.MAX_VERIFICATION_ATTEMPTS:
        return {"success": False, "error": ERR_LOCKED,
                "message": "Session locked. Please contact support."}

    # Date format validation (doesn't count as an attempt)
    if factor_type == FactorType.DOB.value:
        if not validate_date_format(factor_value):
            return {"success": False, "error": ERR_INVALID_DATE_FORMAT,
                    "message": "Date must be in YYYY-MM-DD format (e.g. 1990-05-14)."}

    # Strict comparison
    name_ok = (full_name == account["full_name"])
    factor_ok = False
    if factor_type == FactorType.DOB.value:
        factor_ok = (factor_value == account["dob"])
    elif factor_type == FactorType.AADHAAR_LAST4.value:
        factor_ok = (factor_value == account["aadhaar_last4"])
    elif factor_type == FactorType.PINCODE.value:
        factor_ok = (factor_value == account["pincode"])
    else:
        return {"success": False, "error": "invalid_factor_type",
                "message": "factor_type must be dob, aadhaar_last4, or pincode."}

    if name_ok and factor_ok:
        logger.info("Verification success", session_id=session_id,
                    attempts_used=current_attempts + 1)
        return {"success": True, "balance": account["balance"],
                "message": "Identity verified."}

    _attempts[session_id] = current_attempts + 1
    remaining = settings.MAX_VERIFICATION_ATTEMPTS - _attempts[session_id]

    logger.info(
        "Verification failed",
        session_id=session_id,
        attempt=_attempts[session_id],
        name_ok=name_ok,
        factor_ok=factor_ok,
    )

    if remaining <= 0:
        return {"success": False, "error": ERR_LOCKED,
                "message": "Verification failed. Maximum attempts reached. Session locked.",
                "attempts_remaining": 0}

    return {"success": False, "error": ERR_VERIFICATION_FAILED,
            "message": f"Details did not match. {remaining} attempt(s) remaining.",
            "attempts_remaining": remaining}


def get_balance(session_id: str) -> float | None:
    """Return stored balance (safe to share post-verification)."""
    account = _store.get(session_id)
    return account["balance"] if account else None


def is_account_loaded(session_id: str) -> bool:
    return session_id in _store


def clear_session(session_id: str) -> None:
    """Remove all sensitive data for this session."""
    _store.pop(session_id, None)
    _attempts.pop(session_id, None)
    logger.info("Session data cleared", session_id=session_id)
