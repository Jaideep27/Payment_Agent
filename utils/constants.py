"""Shared string constants used across modules."""

# Tool names (must match OpenAI function names in core/mcp.py)
TOOL_LOOKUP_ACCOUNT = "lookup_account"
TOOL_VERIFY_IDENTITY = "verify_identity"
TOOL_PROCESS_PAYMENT = "process_payment"
TOOL_SEND_AGREEMENT = "send_payment_agreement"
TOOL_SCAN_PII = "scan_pii"
TOOL_SEND_EMAIL = "send_email"
TOOL_GENERATE_QR = "generate_qr_code"
TOOL_PAYMENT_LINK = "generate_payment_link"

# API error codes (from the payment API)
ERR_ACCOUNT_NOT_FOUND = "account_not_found"
ERR_INVALID_AMOUNT = "invalid_amount"
ERR_INSUFFICIENT_BALANCE = "insufficient_balance"
ERR_INVALID_CARD = "invalid_card"
ERR_INVALID_CVV = "invalid_cvv"
ERR_INVALID_EXPIRY = "invalid_expiry"
ERR_NETWORK = "network_error"
ERR_TIMEOUT = "timeout"
ERR_PAYMENT_DECLINED = "payment_declined"
ERR_CARD_DECLINED = "card_declined"
ERR_FRAUD_DETECTED = "fraud_detected"
ERR_PROCESSING_ERROR = "processing_error"

# Internal error codes
ERR_NOT_VERIFIED = "not_verified"
ERR_LOCKED = "locked"
ERR_CLOSED = "closed"
ERR_NO_ACCOUNT = "no_account"
ERR_VERIFICATION_FAILED = "verification_failed"
ERR_INVALID_DATE_FORMAT = "invalid_date_format"
ERR_MAX_RETRIES = "max_retries_exceeded"
