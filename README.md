# PayCollect AI — Payment Collection Agent

Conversational AI agent for end-to-end payment collection with identity verification, secure payment links, DocuSign e-signature, and real-time UI.

**Stack:** OpenAI gpt-5-mini · Multi-agent orchestration · Microsoft Presidio · DocuSign eSign · FastAPI · Fernet + HMAC-SHA256

---

## Project structure

```
payment-agent/
├── agent.py                    # Required evaluator interface (Agent.next())
├── server.py                   # FastAPI web server + payment link routes
├── main.py                     # CLI runner
│
├── config/
│   └── settings.py             # All env vars and constants
│
├── core/
│   ├── mcp.py                  # MCPOrchestrator — decision engine + tool dispatch
│   ├── state.py                # Conversation state (non-sensitive fields only)
│   └── router.py               # Stage → active agent routing
│
├── agents/
│   ├── conversation_agent.py   # Greeting / completed / locked / closed stages
│   ├── verification_agent.py   # Identity collection & verification
│   ├── payment_agent.py        # Card collection & payment link flow
│   ├── compliance_agent.py     # Presidio PII scanning middleware
│   └── recovery_agent.py       # Payment failure prompt builder
│
├── tools/
│   ├── account_api.py          # POST /api/lookup-account (Prodigal)
│   ├── payment_api.py          # POST /api/process-payment (Prodigal)
│   ├── validator.py            # Luhn, CVV, expiry, date, amount validation
│   ├── pii_detector.py         # Microsoft Presidio NLP entity scanner
│   ├── email_service.py        # SMTP payment link + receipt emails
│   └── qr_generator.py         # QR code PNG generator
│
├── services/
│   ├── verification_service.py  # Sensitive PII isolation + strict == comparison
│   ├── payment_service.py       # Card validation + Prodigal API wrapper
│   ├── payment_link_service.py  # Fernet-encrypted + HMAC-signed payment tokens
│   └── document_service.py      # DocuSign envelope delivery
│
├── models/
│   ├── schemas.py              # Pydantic request/response models
│   └── enums.py                # Stage, FactorType, PaymentStatus
│
├── utils/
│   ├── logger.py               # Structured JSON logger (PII-safe)
│   ├── helpers.py              # format_inr, redact_card, new_session_id
│   └── constants.py            # Tool names and error codes
│
├── static/
│   ├── index.html              # Chat UI — conversation + sidebar state panel
│   └── pay.html                # Payment confirmation page (Pay Now flow)
│
├── data/
│   ├── mock_db.json            # Test account reference data
│   └── test_cases.json         # Evaluation scenario definitions
│
├── evaluation/
│   ├── evaluator.py            # Test runner (12 scenarios)
│   ├── llm_judge.py            # LLM-as-Judge scoring (offline only)
│   └── metrics.py              # Metrics computation and reporting
│
├── docs/
│   ├── Design_Document.docx      # Technical design document (architecture, decisions, tradeoffs)
│   ├── sample_conversations.md   # Sample transcripts: happy path, failures, edge cases
│   └── architecture.png          # System architecture diagram
│
├── requirements.txt
├── .env
└── README.md
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_lg    # required by Presidio
```

### 2. Configure `.env`

```bash
OPENAI_API_KEY=sk-proj-...
OPENAI_MODEL=gpt-5-mini
RECEIPT_EMAIL=customer@example.com
DOCUSIGN_DEMO_MODE=true
EMAIL_DEMO_MODE=true
```

---

## Running

### Web UI (recommended)

```bash
uvicorn server:app --port 8000
```

Then open `http://localhost:8000` in your browser.

The chat UI connects to the agent via `POST /api/chat`. The payment confirmation page is served at `/pay/{token}` when a payment link is created.

### Interactive CLI

```bash
python main.py
```

### Programmatic (evaluator interface)

```python
from agent import Agent

agent = Agent()
print(agent.initialize())
# → {"message": "Hello! Could you please provide your account ID?"}

print(agent.next("ACC1001"))
print(agent.next("Nithin Jain"))
print(agent.next("DOB 1990-05-14"))
# → {"message": "Identity verified. Your balance is Rs.1,250.75 ..."}
```

### Evaluation suite

```bash
python evaluation/evaluator.py
```

---

## Test accounts

| Account ID | Full Name                      | DOB        | Aadhaar Last 4 | Pincode | Balance      |
|------------|-------------------------------|------------|----------------|---------|--------------|
| ACC1001    | Nithin Jain                   | 1990-05-14 | 4321           | 400001  | Rs.1,250.75  |
| ACC1002    | Rajarajeswari Balasubramaniam | 1985-11-23 | 9876           | 400002  | Rs.540.00    |
| ACC1003    | Priya Agarwal                 | 1992-08-10 | 2468           | 400003  | Rs.0.00      |
| ACC1004    | Rahul Mehta                   | 1988-02-29 | 1357           | 400004  | Rs.3,200.50  |

Valid test card: `4532015112830366` · CVV `123` · Expiry `12/2027`

---

## DocuSign (live mode)

Set `DOCUSIGN_DEMO_MODE=false` in `.env` and fill in:

```
DOCUSIGN_INTEGRATION_KEY
DOCUSIGN_USER_ID
DOCUSIGN_ACCOUNT_ID
DOCUSIGN_PRIVATE_KEY
DOCUSIGN_BASE_URL
DOCUSIGN_AUTH_SERVER
```
