"""
Central configuration — all constants, limits, and env vars.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── External API ──────────────────────────────────────────────────────────────
API_BASE_URL = "https://se-payment-verification-api.service.external.usea2.aws.prodigaltech.com"
API_TIMEOUT_SECS = 12

# ── OpenAI ────────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_TEMPERATURE: float = 0.0      # deterministic for evaluation
OPENAI_MAX_TOKENS: int = 4096

# ── Agent limits ──────────────────────────────────────────────────────────────
MAX_VERIFICATION_ATTEMPTS: int = 3
MAX_PAYMENT_RETRIES: int = 3

# ── DocuSign ──────────────────────────────────────────────────────────────────
DOCUSIGN_DEMO_MODE: bool = os.environ.get("DOCUSIGN_DEMO_MODE", "true").lower() == "true"
DOCUSIGN_INTEGRATION_KEY: str = os.environ.get("DOCUSIGN_INTEGRATION_KEY", "")
DOCUSIGN_USER_ID: str = os.environ.get("DOCUSIGN_USER_ID", "")
DOCUSIGN_ACCOUNT_ID: str = os.environ.get("DOCUSIGN_ACCOUNT_ID", "")
DOCUSIGN_PRIVATE_KEY: str = os.environ.get("DOCUSIGN_PRIVATE_KEY", "")
DOCUSIGN_BASE_URL: str = os.environ.get("DOCUSIGN_BASE_URL", "https://demo.docusign.net/restapi")
DOCUSIGN_AUTH_SERVER: str = os.environ.get("DOCUSIGN_AUTH_SERVER", "account-d.docusign.com")

# ── Email ─────────────────────────────────────────────────────────────────────
EMAIL_DEMO_MODE: bool = os.environ.get("EMAIL_DEMO_MODE", "true").lower() == "true"
RECEIPT_EMAIL: str = os.environ.get("RECEIPT_EMAIL", "")
SMTP_HOST: str = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER: str = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD: str = os.environ.get("SMTP_PASSWORD", "")
EMAIL_FROM: str = os.environ.get("EMAIL_FROM", "noreply@payment-agent.com")

# ── Payment link security ─────────────────────────────────────────────────────
PAYMENT_LINK_SECRET: str = os.environ.get("PAYMENT_LINK_SECRET", "dev-secret-change-in-production")
FERNET_KEY: str = os.environ.get("FERNET_KEY", "")

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO")
