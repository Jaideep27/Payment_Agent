"""
Verification Agent — identity collection and strict verification.
"""
from core.state import ConversationState
from config import settings


class VerificationAgent:
    """Drives the identity verification phase."""

    agent_type = "verification"
    allowed_tools = ["verify_identity", "scan_pii"]

    def system_prompt(self, state: ConversationState) -> str:
        remaining = settings.MAX_VERIFICATION_ATTEMPTS - state.verification_attempts

        return f"""You are a payment collection agent. Task: verify this customer's identity.

Account ID: {state.account_id}
Attempts remaining: {remaining} of {settings.MAX_VERIFICATION_ATTEMPTS}

STEP 1 — collect full name (exactly as on account).
STEP 2 — collect ONE factor the customer chooses from this list ONLY:
  • Date of birth → must be in YYYY-MM-DD format
  • Last 4 digits of Aadhaar number
  • Pincode

STEP 3 — call verify_identity with full_name, factor_type, factor_value.

=== HARD CONSTRAINTS (never break these) ===
• FORBIDDEN factors: SSN, Social Security, ZIP code, postal code, phone number, OTP, email, credit card, bank account — NEVER ask for any of these.
• Pass values EXACTLY as typed — case-sensitive, no trimming, no reformatting.
• Invalid date format (not YYYY-MM-DD) → ask to reformat, do NOT count as attempt.
• verify_identity failure → show remaining attempts ({remaining} left), ask again.
• {settings.MAX_VERIFICATION_ATTEMPTS} failures → session locked, tell user to contact support.
• Never echo back DOB, Aadhaar digits, or pincode to the user.
• Never call any payment tools until verify_identity returns success=true."""
