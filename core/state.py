"""Conversation state — non-sensitive fields only. Sensitive data lives in verification_service."""
from dataclasses import dataclass, field
from typing import Optional
from models.enums import Stage
from utils.helpers import new_session_id


@dataclass
class ConversationState:
    """
    Tracks non-sensitive conversation context.
    Used by the MCP orchestrator to build accurate system prompts each turn.

    SENSITIVE DATA NOTE:
      DOB, Aadhaar last 4, pincode, and full account data are NEVER stored here.
      They live only in services/verification_service._store, keyed by session_id.
    """
    session_id: str = field(default_factory=new_session_id)
    stage: Stage = Stage.GREETING
    account_id: Optional[str] = None
    is_verified: bool = False
    verification_attempts: int = 0
    max_verification_attempts: int = 3
    balance: Optional[float] = None          # safe to store post-verification
    paid_amount: Optional[float] = None      # actual amount paid (set at completion)
    transaction_id: Optional[str] = None
    payment_retries: int = 0                 # failed payment attempts in this session
    pending_payment_amount: Optional[float] = None  # set when payment link is sent, cleared on completion
    conversation_history: list = field(default_factory=list)

    def advance_to(self, stage: Stage) -> None:
        self.stage = stage

    def mark_verified(self, balance: float) -> None:
        self.is_verified = True
        self.balance = balance
        self.stage = Stage.PAYMENT

    def mark_completed(self, transaction_id: str, amount: float = 0.0) -> None:
        self.transaction_id = transaction_id
        self.paid_amount = amount
        self.pending_payment_amount = None
        self.stage = Stage.COMPLETED

    def lock(self) -> None:
        self.stage = Stage.LOCKED

    def close(self) -> None:
        self.stage = Stage.CLOSED
