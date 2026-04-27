"""
Recovery Agent — handles payment failures and guides the user to a resolution.
Called by core/mcp.py when process_payment returns a failure that may be retryable.
"""
from utils.constants import (
    ERR_INVALID_CARD, ERR_INVALID_CVV, ERR_INVALID_EXPIRY,
    ERR_INSUFFICIENT_BALANCE, ERR_NETWORK, ERR_TIMEOUT,
    ERR_PAYMENT_DECLINED, ERR_CARD_DECLINED, ERR_FRAUD_DETECTED,
    ERR_PROCESSING_ERROR, ERR_MAX_RETRIES,
)

# Maps API error codes to (is_retryable, user_facing_message)
_ERROR_MAP: dict[str, tuple[bool, str]] = {
    ERR_INVALID_CARD: (
        True,
        "The card number you entered doesn't appear to be valid. "
        "Please double-check and re-enter your card number.",
    ),
    ERR_INVALID_CVV: (
        True,
        "The CVV you entered is incorrect. "
        "Please re-enter your 3-digit CVV (or 4 digits for Amex).",
    ),
    ERR_INVALID_EXPIRY: (
        True,
        "Your card appears to be expired or the expiry date is invalid. "
        "Please re-enter the expiry month and year.",
    ),
    ERR_INSUFFICIENT_BALANCE: (
        True,
        "The amount you entered exceeds your outstanding balance. "
        "Please enter a smaller amount.",
    ),
    ERR_NETWORK: (
        True,
        "We encountered a network issue while processing your payment. "
        "Please try again in a moment.",
    ),
    ERR_TIMEOUT: (
        True,
        "The payment service timed out. Please try again.",
    ),
    ERR_PAYMENT_DECLINED: (
        False,
        "Your payment was declined by the payment network. "
        "Please contact your bank or try a different card.",
    ),
    ERR_CARD_DECLINED: (
        False,
        "Your card was declined. "
        "Please contact your bank or use a different card.",
    ),
    ERR_FRAUD_DETECTED: (
        False,
        "This transaction has been flagged and cannot be processed. "
        "Please contact customer support for assistance.",
    ),
    ERR_PROCESSING_ERROR: (
        False,
        "A processing error occurred on our end. "
        "Please contact customer support with your account ID.",
    ),
    ERR_MAX_RETRIES: (
        False,
        "Maximum payment attempts reached for this session. "
        "Please contact customer support to complete your payment.",
    ),
}


def get_recovery_message(error_code: str, balance: float | None = None) -> dict:
    """
    Return recovery guidance for a given payment error code.

    Returns:
        {
            "is_retryable": bool,
            "message": str,
            "action": str   — "ask_user_to_retry" | "close_conversation"
        }
    """
    if error_code in _ERROR_MAP:
        retryable, msg = _ERROR_MAP[error_code]
        action = "ask_user_to_retry" if retryable else "close_conversation"
        return {"is_retryable": retryable, "message": msg, "action": action}

    # Unknown error — treat as terminal
    return {
        "is_retryable": False,
        "message": (
            "We encountered an unexpected error while processing your payment. "
            "Please contact customer support quoting your account ID."
        ),
        "action": "close_conversation",
    }


def build_retry_prompt(error_code: str, balance: float | None = None,
                       retries_used: int = 0, max_retries: int = 3) -> str:
    """Build a system-prompt addition for the LLM when a payment fails."""
    info = get_recovery_message(error_code, balance)
    remaining = max_retries - retries_used
    lines = [
        f"PAYMENT FAILED — error_code: {error_code}",
        f"Retryable: {info['is_retryable']}",
        f"Attempts used: {retries_used}/{max_retries} — {remaining} attempt(s) remaining.",
        f"Suggested message to user: {info['message']}",
    ]
    if info["is_retryable"] and remaining > 0:
        lines.append(
            f"Guide the user to correct the issue and retry. "
            f"Remind them they have {remaining} attempt(s) left."
        )
    else:
        lines.append(
            "DO NOT ask for more card details. "
            "Apologise, inform the user the session is closed, and advise them to contact support."
        )
    return "\n".join(lines)
