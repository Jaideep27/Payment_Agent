"""
Secure payment link service.

Token format : {uuid4}.{hmac_sha256_hex}
  - HMAC prevents token forgery without a DB lookup
  - The raw UUID is the storage key; the signature proves authenticity

Storage      : uuid → { account_id, amount, card_enc (Fernet), ... }
  - Card details are Fernet-encrypted at rest in memory
  - Even if process memory is inspected, card numbers are ciphertext

TTL          : 30 minutes (auto-expired on read)
Single-use   : consume() deletes on retrieval

Fernet key   : Set FERNET_KEY in .env (run:
               python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
               If unset, a random key is generated per process start (fine for dev).
"""
import hashlib
import hmac as _hmac
import json
import time
import uuid

from cryptography.fernet import Fernet

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# Module-level pending payment store  { raw_uuid → encrypted payload }
_pending: dict[str, dict] = {}

# Fernet key — stable within one process run even if env var is unset
_auto_key: bytes = Fernet.generate_key()


# ── Crypto helpers ─────────────────────────────────────────────────────────────

def _cipher() -> Fernet:
    key = settings.FERNET_KEY
    if not key:
        logger.warning("FERNET_KEY not set — using auto-generated key (tokens won't survive restart)")
        return Fernet(_auto_key)
    return Fernet(key.encode() if isinstance(key, str) else key)


def _sign(raw: str) -> str:
    secret = (settings.PAYMENT_LINK_SECRET or "dev-secret").encode()
    return _hmac.new(secret, raw.encode(), hashlib.sha256).hexdigest()


def _make_token(raw: str) -> str:
    return f"{raw}.{_sign(raw)}"


def _verify(token: str) -> str | None:
    """Returns raw UUID if HMAC is valid, None otherwise."""
    parts = token.split(".", 1)
    if len(parts) != 2:
        return None
    raw, sig = parts
    if not _hmac.compare_digest(_sign(raw), sig):
        return None
    return raw


# ── Public API ─────────────────────────────────────────────────────────────────

def create(
    account_id: str,
    amount: float,
    card: dict,
    recipient_email: str,
    recipient_name: str,
    session_id: str,
    original_balance: float = 0.0,
    base_url: str = "http://localhost:8000",
) -> dict:
    """
    Create a secure pending payment.

    Args:
        card: {"cardholder_name", "card_number", "cvv", "expiry_month", "expiry_year"}

    Returns:
        {"token": str, "url": str}
    """
    raw = str(uuid.uuid4())
    token = _make_token(raw)
    card_enc = _cipher().encrypt(json.dumps(card).encode()).decode()

    _pending[raw] = {
        "account_id":       account_id,
        "amount":           amount,
        "card_enc":         card_enc,
        "recipient_email":  recipient_email,
        "recipient_name":   recipient_name,
        "session_id":       session_id,
        "original_balance": original_balance,
        "created_at":       time.time(),
    }

    url = f"{base_url}/pay/{token}"
    logger.info("Payment link created", account_id=account_id, amount=amount)
    return {"token": token, "url": url}


def get(token: str) -> dict | None:
    """
    Retrieve a pending payment without consuming it.
    Returns None if the token is invalid, forged, or expired (>30 min).
    The returned dict includes a decrypted 'card' field.
    """
    raw = _verify(token)
    if not raw or raw not in _pending:
        return None

    data = _pending[raw]
    if time.time() - data["created_at"] > 1800:
        del _pending[raw]
        logger.info("Payment link expired", raw=raw)
        return None

    card = json.loads(_cipher().decrypt(data["card_enc"].encode()))
    return {k: v for k, v in data.items() if k != "card_enc"} | {"card": card}


def consume(token: str) -> dict | None:
    """
    Retrieve AND delete a pending payment (single-use).
    Returns None if the token is invalid, forged, or expired.
    """
    data = get(token)
    if data:
        raw = _verify(token)
        if raw and raw in _pending:
            del _pending[raw]
            logger.info("Payment link consumed", account_id=data.get("account_id"))
    return data
