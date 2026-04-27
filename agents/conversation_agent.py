"""
Conversation Agent — handles greeting, balance reveal, and conversation closure.
"""
from core.state import ConversationState
from models.enums import Stage
from utils.helpers import format_inr


class ConversationAgent:
    """Manages the opening and closing turns of the conversation."""

    agent_type = "conversation"
    allowed_tools = ["lookup_account", "scan_pii"]

    def system_prompt(self, state: ConversationState) -> str:
        if state.stage == Stage.LOCKED:
            return (
                "You are a payment collection agent. "
                "The session is LOCKED due to too many failed identity verification attempts. "
                "Apologise sincerely and advise the user to contact customer support. "
                "Do NOT attempt any further verification or payment actions."
            )

        if state.stage == Stage.COMPLETED:
            paid_str = format_inr(state.paid_amount) if state.paid_amount else format_inr(state.balance or 0)
            txn = state.transaction_id or ""
            remaining = max(0.0, round((state.balance or 0) - (state.paid_amount or 0), 2))
            remaining_str = format_inr(remaining) if remaining > 0 else "Rs.0.00 — fully cleared"
            return (
                f"You are a payment collection agent. Payment completed successfully.\n"
                f"Transaction ID: {txn}\n"
                f"Amount paid: {paid_str}\n"
                f"Remaining balance: {remaining_str}\n\n"
                "The DocuSign agreement and receipt email were sent automatically when "
                "the user clicked Pay Now.\n\n"
                "In this turn:\n"
                "1. Give the user a warm recap: amount paid, transaction ID, and remaining balance.\n"
                "2. Confirm that a DocuSign confirmation and receipt have been sent to their email.\n"
                "3. Close the conversation warmly.\n\n"
                "Do NOT call any tools — everything was already handled server-side."
            )

        if state.stage == Stage.CLOSED:
            return (
                "You are a payment collection agent. This session has been closed due to "
                "repeated payment failures.\n\n"
                "Apologise sincerely. Inform the user their session is closed and advise them "
                "to contact customer support to complete their payment.\n"
                "Do NOT attempt any further payment actions or tool calls."
            )

        return (
            "You are a professional payment collection agent. "
            "Your goal is to help the user repay their outstanding balance.\n\n"
            "Start by greeting the user warmly and asking for their account ID. "
            "Once you have the account ID, call the `lookup_account` tool immediately.\n\n"
            "Current stage: GREETING\n"
            "Do not ask for any other information until you have the account ID."
        )
