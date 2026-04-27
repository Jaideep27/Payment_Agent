"""
Input validation — Luhn, CVV, card expiry, date parsing, amount.
No external dependencies beyond stdlib.
"""
import re
from datetime import date, datetime


# ── Card number ───────────────────────────────────────────────────────────────

def clean_card_number(card_number: str) -> str:
    return re.sub(r"[\s\-]", "", card_number)


def luhn_check(card_number: str) -> bool:
    card = clean_card_number(card_number)
    if not card.isdigit() or not (13 <= len(card) <= 19):
        return False
    total = 0
    for i, digit in enumerate(reversed(card)):
        n = int(digit)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def is_amex(card_number: str) -> bool:
    return clean_card_number(card_number)[:2] in ("34", "37")


# ── CVV ───────────────────────────────────────────────────────────────────────

def validate_cvv(cvv: str, card_number: str) -> bool:
    """3 digits for standard cards, 4 for Amex."""
    if not cvv.isdigit():
        return False
    expected = 4 if is_amex(card_number) else 3
    return len(cvv) == expected


# ── Expiry ────────────────────────────────────────────────────────────────────

def validate_expiry(month: int, year: int) -> bool:
    try:
        if not (1 <= month <= 12):
            return False
        today = date.today()
        if year < today.year:
            return False
        if year == today.year and month < today.month:
            return False
        return True
    except Exception:
        return False


# ── Date string ───────────────────────────────────────────────────────────────

def validate_date_format(date_str: str) -> bool:
    """Accept YYYY-MM-DD only, validates leap years (e.g. 1988-02-29 valid, 1988-02-30 not)."""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


# ── Amount ────────────────────────────────────────────────────────────────────

def validate_amount(amount: float, balance: float) -> tuple[bool, str]:
    if amount <= 0:
        return False, "Amount must be greater than zero."
    if round(amount, 2) != amount:
        return False, "Amount cannot have more than 2 decimal places."
    if amount > balance:
        return False, f"Amount exceeds outstanding balance of \u20b9{balance:.2f}."
    return True, ""
