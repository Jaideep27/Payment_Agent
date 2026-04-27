"""General-purpose utility functions."""
import uuid
from datetime import datetime, timezone


def new_session_id() -> str:
    return str(uuid.uuid4())


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_truncate(text: str, max_len: int = 120) -> str:
    return text if len(text) <= max_len else text[:max_len] + "…"


def redact_card(card_number: str) -> str:
    """Return last-4 masked version: ****-****-****-1234"""
    clean = card_number.replace(" ", "").replace("-", "")
    return f"****-****-****-{clean[-4:]}" if len(clean) >= 4 else "****"


def format_inr(amount: float) -> str:
    return f"\u20b9{amount:,.2f}"
