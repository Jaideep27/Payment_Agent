"""
MCP Orchestrator (Model Control Plane)
=======================================
Central decision engine that:
  1. Routes each conversation turn to the appropriate specialised agent.
  2. Runs the OpenAI function-calling loop.
  3. Dispatches tool calls to the correct service/tool implementation.
  4. Enforces hard security rules (verification gate, data isolation).
  5. Passes all input/output through the compliance agent.

Tool security model:
  - lookup_account  : stores sensitive data in verification_service; returns only account_id.
  - verify_identity : comparison happens in verification_service; result is pass/fail only.
  - process_payment : gated on state.is_verified; validated before API call.
  - All others      : called directly with no sensitive data involved.
"""
import json
from openai import OpenAI
from config import settings
from core.state import ConversationState
from core import router
from models.enums import Stage
from agents import compliance_agent
from agents.recovery_agent import build_retry_prompt, get_recovery_message
from services import verification_service, payment_service, document_service, payment_link_service
from tools import account_api, pii_detector, email_service, qr_generator
from utils.logger import get_logger
from utils.helpers import format_inr

logger = get_logger(__name__)

# ── OpenAI tool definitions ───────────────────────────────────────────────────

_ALL_TOOL_DEFS: dict[str, dict] = {
    "lookup_account": {
        "type": "function",
        "function": {
            "name": "lookup_account",
            "description": (
                "Fetch account details by account ID. "
                "Call immediately when the user provides their account ID. "
                "Sensitive fields are stored internally — only account_id is returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "account_id": {"type": "string", "description": "e.g. ACC1001"}
                },
                "required": ["account_id"],
            },
        },
    },
    "verify_identity": {
        "type": "function",
        "function": {
            "name": "verify_identity",
            "description": (
                "Verify the user's identity. Call ONLY after lookup_account succeeds. "
                "Requires full name AND one of: dob (YYYY-MM-DD), aadhaar_last4, pincode. "
                "Pass values exactly as the user typed — matching is case-sensitive and exact."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "full_name":     {"type": "string"},
                    "factor_type":   {"type": "string", "enum": ["dob", "aadhaar_last4", "pincode"]},
                    "factor_value":  {"type": "string"},
                },
                "required": ["full_name", "factor_type", "factor_value"],
            },
        },
    },
    "process_payment": {
        "type": "function",
        "function": {
            "name": "process_payment",
            "description": (
                "Process a card payment. Call ONLY after verify_identity returns success=true. "
                "Collects and validates card details before calling the payment API."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "amount":           {"type": "number"},
                    "cardholder_name":  {"type": "string"},
                    "card_number":      {"type": "string"},
                    "cvv":              {"type": "string"},
                    "expiry_month":     {"type": "integer"},
                    "expiry_year":      {"type": "integer"},
                },
                "required": ["amount", "cardholder_name", "card_number",
                             "cvv", "expiry_month", "expiry_year"],
            },
        },
    },
    "send_payment_agreement": {
        "type": "function",
        "function": {
            "name": "send_payment_agreement",
            "description": (
                "Send a DocuSign payment confirmation for e-signature. "
                "Call after a successful payment to send a signed receipt."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "recipient_email": {"type": "string"},
                    "recipient_name":  {"type": "string"},
                    "amount":          {"type": "number"},
                },
                "required": ["recipient_email", "recipient_name", "amount"],
            },
        },
    },
    "send_email": {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": (
                "Send a payment-related email. "
                "Supply payment_url (from create_payment_link) for a payment link email. "
                "Supply transaction_id for a post-payment receipt email."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "to_address":     {"type": "string"},
                    "recipient_name": {"type": "string"},
                    "amount":         {"type": "number"},
                    "transaction_id": {"type": "string",
                                       "description": "Set for receipt emails after payment."},
                    "payment_url":    {"type": "string",
                                       "description": "Set for payment link emails (from create_payment_link)."},
                },
                "required": ["to_address", "recipient_name", "amount"],
            },
        },
    },
    "scan_pii": {
        "type": "function",
        "function": {
            "name": "scan_pii",
            "description": (
                "Scan a text for PII using Microsoft Presidio. "
                "Use to sanitise user inputs before logging."
            ),
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
        },
    },
    "generate_qr_code": {
        "type": "function",
        "function": {
            "name": "generate_qr_code",
            "description": "Generate a QR code encoding a URL or reference string.",
            "parameters": {
                "type": "object",
                "properties": {"data": {"type": "string"}},
                "required": ["data"],
            },
        },
    },
    "create_payment_link": {
        "type": "function",
        "function": {
            "name": "create_payment_link",
            "description": (
                "Create a secure, HMAC-signed payment link. "
                "Call after collecting ALL card details and the payment amount. "
                "Card details are Fernet-encrypted server-side. "
                "Returns a payment_url to embed in the email via send_email."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "amount":          {"type": "number"},
                    "cardholder_name": {"type": "string"},
                    "card_number":     {"type": "string"},
                    "cvv":             {"type": "string"},
                    "expiry_month":    {"type": "integer"},
                    "expiry_year":     {"type": "integer"},
                    "recipient_email": {"type": "string"},
                    "recipient_name":  {"type": "string"},
                },
                "required": [
                    "amount", "cardholder_name", "card_number",
                    "cvv", "expiry_month", "expiry_year",
                    "recipient_email", "recipient_name",
                ],
            },
        },
    },
}


def _tools_for_agent(agent) -> list[dict]:
    return [_ALL_TOOL_DEFS[name] for name in agent.allowed_tools if name in _ALL_TOOL_DEFS]


# ── Orchestrator ──────────────────────────────────────────────────────────────

class MCPOrchestrator:
    """
    Core decision engine. One instance per Agent session.
    Manages the OpenAI loop, tool dispatch, and state transitions.
    """

    def __init__(self, state: ConversationState):
        self.state = state
        self._openai = OpenAI(api_key=settings.OPENAI_API_KEY)
        self._last_payment_error: str | None = None   # for recovery agent context

    def initialize(self) -> str:
        """
        Generate the opening greeting without putting any user message in history.
        Call once at session start; subsequent turns use run().
        """
        active_agent = router.get_agent(self.state.stage)
        response = self._openai.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": active_agent.system_prompt(self.state)},
                {"role": "user",   "content": "__START__"},   # hidden trigger, not stored
            ],
            tools=None,
            tool_choice=None,
            max_completion_tokens=settings.OPENAI_MAX_TOKENS,
        )
        text = response.choices[0].message.content or ""
        # Only the assistant opening goes into history — no user noise
        self.state.conversation_history.append({"role": "assistant", "content": text})
        return text

    def run(self, user_input: str) -> str:
        """
        Process one turn. Returns the agent's text response.
        """
        # Compliance: scan user input for unexpected PII
        compliance_agent.scan_user_input(user_input, self.state)

        self.state.conversation_history.append({"role": "user", "content": user_input})

        active_agent = router.get_agent(self.state.stage)
        tools = _tools_for_agent(active_agent)

        # Build system prompt (may include recovery context if last payment failed)
        system_prompt = active_agent.system_prompt(self.state)
        if self._last_payment_error and self.state.stage == Stage.PAYMENT:
            system_prompt += "\n\n" + build_retry_prompt(
                self._last_payment_error,
                self.state.balance,
                retries_used=self.state.payment_retries,
                max_retries=settings.MAX_PAYMENT_RETRIES,
            )
            self._last_payment_error = None

        # OpenAI function-calling loop
        while True:
            response = self._openai.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "system", "content": system_prompt},
                          *self.state.conversation_history],
                tools=tools or None,
                tool_choice="auto" if tools else None,
                max_completion_tokens=settings.OPENAI_MAX_TOKENS,
            )

            msg = response.choices[0].message

            if msg.tool_calls:
                prev_stage = self.state.stage
                self.state.conversation_history.append(msg.model_dump(exclude_unset=True))
                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments)
                    result = self._dispatch(tc.function.name, args)
                    self.state.conversation_history.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result),
                    })
                # If a tool call caused a stage transition, refresh the system
                # prompt and tool list for the next iteration so the LLM has
                # the correct context (e.g. VERIFICATION → PAYMENT handoff).
                if self.state.stage != prev_stage:
                    active_agent = router.get_agent(self.state.stage)
                    tools = _tools_for_agent(active_agent)
                    system_prompt = active_agent.system_prompt(self.state)
            else:
                text = (msg.content or "").strip()
                if not text:
                    text = self._state_fallback()
                # Compliance: scan agent response
                compliance_agent.scan_agent_response(text, self.state)
                self.state.conversation_history.append({"role": "assistant", "content": text})
                return text

    def _state_fallback(self) -> str:
        """Return a meaningful hardcoded message when the LLM produces empty content."""
        s = self.state
        if s.stage == Stage.IDENTITY_VERIFICATION:
            remaining = settings.MAX_VERIFICATION_ATTEMPTS - s.verification_attempts
            return (
                f"To verify your identity, please provide your full name "
                f"and one of: date of birth (YYYY-MM-DD), last 4 digits of Aadhaar, or pincode. "
                f"({remaining} attempt(s) remaining)"
            )
        if s.stage == Stage.PAYMENT:
            balance_str = format_inr(s.balance) if s.balance is not None else "unknown"
            return (
                f"Identity verified. Your outstanding balance is {balance_str}. "
                f"How much would you like to pay? Please also provide your card details."
            )
        if s.stage == Stage.COMPLETED:
            return (
                f"Your payment was processed successfully. "
                f"Transaction ID: {s.transaction_id}. "
                f"A receipt and DocuSign confirmation have been sent to your email."
            )
        if s.stage == Stage.LOCKED:
            return "Your session has been locked due to too many failed verification attempts. Please contact customer support."
        if s.stage == Stage.CLOSED:
            return "Your session has been closed. Please contact customer support to complete your payment."
        return "How can I help you? Please provide your account ID to get started."

    # ── Tool dispatch ─────────────────────────────────────────────────────────

    def _dispatch(self, name: str, args: dict) -> dict:
        logger.info(
            "Tool dispatch",
            tool=name,
            session_id=self.state.session_id,
            safe_args={k: "***" if k in ("cvv", "card_number") else v for k, v in args.items()},
        )

        if name == "lookup_account":
            return self._handle_lookup(args)
        if name == "verify_identity":
            return self._handle_verify(args)
        if name == "process_payment":
            return self._handle_payment(args)
        if name == "send_payment_agreement":
            return self._handle_docusign(args)
        if name == "send_email":
            return self._handle_email(args)
        if name == "scan_pii":
            return pii_detector.scan_pii(args.get("text", ""))
        if name == "generate_qr_code":
            result = qr_generator.generate_qr_base64(args.get("data", ""))
            result.pop("png_bytes", None)   # strip binary from JSON
            return result
        if name == "create_payment_link":
            return self._handle_create_payment_link(args)
        return {"error": f"Unknown tool: {name}"}

    def _handle_lookup(self, args: dict) -> dict:
        if verification_service.is_account_loaded(self.state.session_id):
            return {"success": True, "account_id": self.state.account_id,
                    "message": "Account already loaded."}

        account_id = str(args.get("account_id", "")).strip()
        raw = account_api.lookup_account(account_id)

        if "error" in raw and raw["error"] != "account_not_found":
            return raw  # network/timeout error

        error_code = raw.get("error_code") or raw.get("error")
        if error_code == "account_not_found" or "error" in raw:
            return {"success": False, "error": "account_not_found",
                    "message": "No account found with that ID. Please re-enter."}

        # Store sensitive data in isolation layer
        verification_service.store_account(self.state.session_id, raw)
        self.state.account_id = raw["account_id"]
        self.state.advance_to(Stage.IDENTITY_VERIFICATION)

        # Return ONLY non-sensitive info
        return {"success": True, "account_id": raw["account_id"],
                "message": "Account found. Proceed with identity verification."}

    def _handle_verify(self, args: dict) -> dict:
        if not verification_service.is_account_loaded(self.state.session_id):
            return {"success": False, "error": "no_account"}

        if self.state.is_verified:
            return {"success": True, "balance": self.state.balance, "message": "Already verified."}

        if self.state.stage == Stage.LOCKED:
            return {"success": False, "error": "locked",
                    "message": "Session is locked. Please contact support."}

        result = verification_service.verify(
            session_id=self.state.session_id,
            full_name=args.get("full_name", ""),
            factor_type=args.get("factor_type", ""),
            factor_value=args.get("factor_value", ""),
        )

        if result.get("success"):
            self.state.mark_verified(result["balance"])
        elif result.get("error") == "locked":
            self.state.lock()
        elif result.get("error") == "verification_failed":
            self.state.verification_attempts += 1

        return result

    def _handle_payment(self, args: dict) -> dict:
        # Hard gate: must be verified
        if not self.state.is_verified:
            return {"success": False, "error": "not_verified",
                    "message": "Identity must be verified before payment."}

        # Hard gate: retry limit
        if self.state.payment_retries >= settings.MAX_PAYMENT_RETRIES:
            self.state.close()
            return {"success": False, "error_code": "max_retries_exceeded",
                    "message": "Maximum payment attempts reached. Session closed."}

        amount = float(args.get("amount", 0))
        result = payment_service.process_payment(
            account_id=self.state.account_id,
            amount=amount,
            cardholder_name=str(args.get("cardholder_name", "")),
            card_number=str(args.get("card_number", "")),
            cvv=str(args.get("cvv", "")),
            expiry_month=int(args.get("expiry_month", 0)),
            expiry_year=int(args.get("expiry_year", 0)),
            balance=self.state.balance or 0,
        )

        if result.get("success"):
            txn_id = result.get("transaction_id", "")
            self.state.mark_completed(txn_id, amount)
            remaining = max(0.0, round((self.state.balance or 0) - amount, 2))
            cardholder = str(args.get("cardholder_name", ""))
            document_service.send_payment_agreement(
                recipient_email=settings.RECEIPT_EMAIL,
                recipient_name=cardholder,
                amount=amount,
                account_id=self.state.account_id or "",
                transaction_id=txn_id,
                remaining_balance=remaining,
            )
            email_service.send_payment_receipt(
                to_address=settings.RECEIPT_EMAIL,
                recipient_name=cardholder,
                account_id=self.state.account_id or "",
                amount=amount,
                transaction_id=txn_id,
                remaining_balance=remaining,
            )
        else:
            error_code = result.get("error_code", "unknown")
            self.state.payment_retries += 1
            self._last_payment_error = error_code
            # Non-retryable errors or limit reached → close session
            recovery = get_recovery_message(error_code)
            if not recovery["is_retryable"] or self.state.payment_retries >= settings.MAX_PAYMENT_RETRIES:
                self.state.close()

        return result

    def _handle_docusign(self, args: dict) -> dict:
        return document_service.send_payment_agreement(
            recipient_email=str(args.get("recipient_email", "")),
            recipient_name=str(args.get("recipient_name", "")),
            amount=float(args.get("amount", self.state.balance or 0)),
            account_id=self.state.account_id or "",
        )

    def _handle_email(self, args: dict) -> dict:
        payment_url = str(args.get("payment_url", "")).strip()
        if payment_url:
            return email_service.send_payment_link_email(
                to_address=str(args.get("to_address", "")),
                recipient_name=str(args.get("recipient_name", "")),
                account_id=self.state.account_id or "",
                amount=float(args.get("amount", 0)),
                payment_url=payment_url,
            )
        return email_service.send_payment_receipt(
            to_address=str(args.get("to_address", "")),
            recipient_name=str(args.get("recipient_name", "")),
            account_id=self.state.account_id or "",
            amount=float(args.get("amount", 0)),
            transaction_id=str(args.get("transaction_id", self.state.transaction_id or "")),
        )

    def _handle_create_payment_link(self, args: dict) -> dict:
        if not self.state.is_verified:
            return {"success": False, "error": "not_verified",
                    "message": "Identity must be verified before creating a payment link."}

        amount       = float(args.get("amount", 0))
        card_number  = str(args.get("card_number", ""))
        cvv          = str(args.get("cvv", ""))
        expiry_month = int(args.get("expiry_month", 0))
        expiry_year  = int(args.get("expiry_year", 0))

        # Re-use the shared validation from payment_service
        error = payment_service.validate_card(
            amount=amount,
            card_number=card_number,
            cvv=cvv,
            expiry_month=expiry_month,
            expiry_year=expiry_year,
            balance=self.state.balance or 0,
        )
        if error:
            return error

        from tools.validator import clean_card_number
        result = payment_link_service.create(
            account_id=self.state.account_id or "",
            amount=amount,
            card={
                "cardholder_name": str(args.get("cardholder_name", "")),
                "card_number":     clean_card_number(card_number),
                "cvv":             cvv,
                "expiry_month":    expiry_month,
                "expiry_year":     expiry_year,
            },
            recipient_email=str(args.get("recipient_email", "")),
            recipient_name=str(args.get("recipient_name", "")),
            session_id=self.state.session_id,
            original_balance=self.state.balance or 0.0,
        )
        # Track pending amount — used by system prompt + sidebar UI
        self.state.pending_payment_amount = amount
        return {
            "success": True,
            "payment_url": result["url"],
            "message": "Secure payment link created. Call send_email with this payment_url.",
        }
