"""
Payment Service — business logic wrapper around the payment API.
Performs client-side validation before calling the API, saving a network round-trip.
"""
from tools.payment_api import process_payment as _api_call
from tools.validator import (
    clean_card_number, luhn_check, validate_cvv, validate_expiry, validate_amount
)
from utils.logger import get_logger

logger = get_logger(__name__)


def validate_card(
    amount: float,
    card_number: str,
    cvv: str,
    expiry_month: int,
    expiry_year: int,
    balance: float,
) -> dict | None:
    """
    Validate card inputs client-side.
    Returns an error dict on failure, None on success.
    Shared by process_payment and create_payment_link.
    """
    card = clean_card_number(card_number)

    ok, reason = validate_amount(amount, balance)
    if not ok:
        return {"success": False, "error_code": "invalid_amount", "message": reason}

    if not luhn_check(card):
        return {"success": False, "error_code": "invalid_card",
                "message": "Card number is invalid. Please re-enter your card number."}

    expected_cvv = 4 if card[:2] in ("34", "37") else 3
    if not validate_cvv(cvv, card):
        return {"success": False, "error_code": "invalid_cvv",
                "message": f"CVV must be {expected_cvv} digits. Please re-enter."}

    if not validate_expiry(expiry_month, expiry_year):
        return {"success": False, "error_code": "invalid_expiry",
                "message": "Card is expired or expiry date is invalid. Please re-enter."}

    return None


def process_payment(
    account_id: str,
    amount: float,
    cardholder_name: str,
    card_number: str,
    cvv: str,
    expiry_month: int,
    expiry_year: int,
    balance: float,
) -> dict:
    """
    Validate card inputs then call the payment API.

    Returns API response dict, or a structured error dict.
    """
    error = validate_card(amount, card_number, cvv, expiry_month, expiry_year, balance)
    if error:
        return error

    card = clean_card_number(card_number)
    return _api_call(
        account_id=account_id,
        amount=amount,
        cardholder_name=cardholder_name,
        card_number=card,
        cvv=cvv,
        expiry_month=expiry_month,
        expiry_year=expiry_year,
    )
