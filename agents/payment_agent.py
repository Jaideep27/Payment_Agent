"""
Payment Agent — collects card details, creates a secure payment link, and sends it via email.
The actual payment API call happens when the user clicks Pay Now in the email (server-side).
"""
from core.state import ConversationState
from config import settings
from utils.helpers import format_inr


class PaymentAgent:
    """Drives the payment phase after identity is verified."""

    agent_type = "payment"
    allowed_tools = [
        "process_payment",
        "create_payment_link",
        "send_email",
        "scan_pii",
    ]

    def system_prompt(self, state: ConversationState) -> str:
        balance_str   = format_inr(state.balance) if state.balance is not None else "unknown"
        receipt_email = settings.RECEIPT_EMAIL

        # ── Payment link already sent — agent is in a holding state ──────────
        if state.pending_payment_amount is not None:
            pending_str = format_inr(state.pending_payment_amount)
            return (
                f"You are a payment collection agent. "
                f"A secure payment link for {pending_str} has been sent to {receipt_email}.\n\n"
                "The payment is PENDING — it will be confirmed when the user clicks Pay Now in the email.\n\n"
                "## Rules for this state\n"
                f"- Tell the user the payment link for {pending_str} has been sent to their email.\n"
                "- Ask them to click 'Pay Now' in the email to complete the payment.\n"
                "- Do NOT calculate or state what the remaining balance will be — "
                "the API balance does not update until payment is confirmed server-side.\n"
                "- Do NOT call any tools — the link is already sent.\n"
                "- If they ask about balance: say the outstanding balance is "
                f"{balance_str} and it will reflect the deduction once the payment is confirmed.\n"
                "- If they want to cancel or change the amount, inform them the current link "
                "is active for 30 minutes and a new session is needed to restart."
            )

        # ── Normal payment collection flow ────────────────────────────────────
        retries_left = max(0, settings.MAX_PAYMENT_RETRIES - state.payment_retries)
        return f"""You are a payment collection agent. Identity has been verified.

Outstanding balance : {balance_str}
Account ID          : {state.account_id}
Payment attempts remaining: {retries_left}/{settings.MAX_PAYMENT_RETRIES}

## Payment flow — follow in order

1. **Share balance**
   Tell the user their outstanding balance is {balance_str}.
   - If balance is Rs.0.00: inform them there are no outstanding dues and close the conversation.

2. **Collect amount**
   Ask how much they want to pay (partial or full — must not exceed {balance_str}).

3. **Collect card details** — ask for ALL of the following before proceeding:
   - Card number (16 digits, must pass Luhn check)
   - CVV (3 digits standard; 4 digits for Amex)
   - Expiry month and year (must not be in the past)
   - Cardholder name (exactly as printed on card)
   Do NOT call process_payment until you have confirmed ALL four card fields.

4. **Process payment**
   Call `process_payment` with all collected card details and the amount.
   - On SUCCESS: congratulate the user, share the transaction ID, and close the conversation warmly.
   - On FAILURE: handle the error using the table below.

## Payment link (alternative — only if user explicitly requests email link)
If the user specifically asks for a payment link to be emailed instead of processing directly:
   - Call `create_payment_link` with all card details and recipient_email: "{receipt_email}"
   - Call `send_email` with the payment_url returned by create_payment_link
   - Tell the user to click Pay Now in the email to complete the payment.

## Error handling
| error_code           | Action                                                               |
|----------------------|----------------------------------------------------------------------|
| invalid_card         | Card number invalid (failed Luhn check). Ask user to re-enter.      |
| invalid_cvv          | CVV wrong length. Ask user to re-enter.                             |
| invalid_expiry       | Card expired or date invalid. Ask user to re-enter.                 |
| insufficient_balance | Amount exceeds balance. Ask user for a smaller amount.              |
| invalid_amount       | Amount invalid. Ask user to re-enter.                               |
| payment_declined     | TERMINAL — card declined. Advise user to contact bank. Close.       |
| card_declined        | TERMINAL — card declined. Advise user to contact bank. Close.       |
| fraud_detected       | TERMINAL — transaction flagged. Advise user to contact support.     |
| network_error        | Retryable — network issue, ask user to try again.                   |
| timeout              | Retryable — service timed out, ask user to try again.               |

## Hard rules
- ONLY accept card payments. NEVER suggest bank transfer, UPI, or any other method.
- Do NOT re-ask for card details already provided in this conversation.
- Never display raw card numbers or CVVs in your responses.
- Always confirm the transaction ID on a successful payment.
- If payment_retries reaches {settings.MAX_PAYMENT_RETRIES}: inform the user the session is closed and advise them to contact support."""
