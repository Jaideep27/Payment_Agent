"""
FastAPI web server — wraps Agent.next() as an HTTP API and serves the frontend.

Run:
    uvicorn server:app --port 8000
"""
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

load_dotenv()

from agent import Agent  # noqa: E402 — needs dotenv loaded first
from services import document_service, payment_link_service
from tools.email_service import send_payment_receipt
from tools.payment_api import process_payment as _payment_api_call

app = FastAPI(title="PayCollect Agent")

# Per-session Agent instances  (session_id → Agent)
_sessions: dict[str, Agent] = {}


def _resolve(request: Request, body: dict | None = None) -> tuple[str, bool]:
    """
    Return (session_id, is_new).
    Reads session_id from X-Session-Id header or body field.
    Creates a fresh entry when the id is unknown or absent.
    """
    sid = request.headers.get("X-Session-Id") or (body or {}).get("session_id") or ""
    sid = sid.strip()
    if sid and sid in _sessions:
        return sid, False
    new_sid = str(uuid.uuid4())
    _sessions[new_sid] = Agent()
    return new_sid, True


def _state_dict(agent: Agent) -> dict:
    s = agent.state
    return {
        "stage":                  s.stage.value,
        "account_id":             s.account_id,
        "is_verified":            s.is_verified,
        "balance":                s.balance,
        "paid_amount":            s.paid_amount,
        "transaction_id":         s.transaction_id,
        "payment_retries":        s.payment_retries,
        "pending_payment_amount": s.pending_payment_amount,
    }


@app.get("/api/state")
async def get_state(request: Request):
    """Lightweight state poll — used by the frontend to detect payment confirmation."""
    sid = request.headers.get("X-Session-Id", "").strip()
    if not sid or sid not in _sessions:
        return JSONResponse({"error": "no_session"}, status_code=404)
    return JSONResponse({
        "state": _state_dict(_sessions[sid]),
        "session_id": sid,
    })


@app.post("/api/start")
async def start(request: Request):
    sid, _ = _resolve(request)
    agent = _sessions[sid]
    result = agent.initialize()
    return JSONResponse({
        "message": result["message"],
        "state": _state_dict(agent),
        "session_id": sid,
    })


@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    message = (body.get("message") or "").strip()
    if not message:
        return JSONResponse({"error": "empty message"}, status_code=400)

    sid, is_new = _resolve(request, body)
    agent = _sessions[sid]

    if is_new:
        result = agent.initialize()
        return JSONResponse({
            "message": result["message"],
            "state": _state_dict(agent),
            "session_id": sid,
            "session_reset": True,
        })

    # Internal trigger sent by the poller after payment confirmation
    if message == "__PAYMENT_CONFIRMED__":
        message = "My payment has just been confirmed."

    result = agent.next(message)
    return JSONResponse({
        "message": result["message"],
        "state": _state_dict(agent),
        "session_id": sid,
    })


@app.post("/api/reset")
async def reset(request: Request):
    # Invalidate the old session
    old_sid = request.headers.get("X-Session-Id", "").strip()
    if old_sid in _sessions:
        del _sessions[old_sid]
    new_sid = str(uuid.uuid4())
    _sessions[new_sid] = Agent()
    return JSONResponse({"status": "ok", "session_id": new_sid})


# ── Payment link routes (must be before the static catch-all) ─────────────────

@app.get("/pay/{token}")
async def payment_page(token: str):
    """Serve the payment confirmation page."""
    return FileResponse(str(Path(__file__).parent / "static" / "pay.html"))


@app.get("/api/payment-info/{token}")
async def payment_info(token: str):
    """Return non-sensitive payment info for the confirmation page to display."""
    data = payment_link_service.get(token)
    if not data:
        return JSONResponse({"error": "invalid_or_expired"}, status_code=404)
    return JSONResponse({
        "account_id":     data["account_id"],
        "amount":         data["amount"],
        "recipient_name": data["recipient_name"],
    })


@app.post("/pay/{token}/confirm")
async def confirm_payment(token: str):
    """Process the payment when the user clicks Pay Now."""
    data = payment_link_service.consume(token)
    if not data:
        return JSONResponse(
            {"success": False, "error": "invalid_or_expired_link"},
            status_code=400,
        )

    card   = data["card"]
    result = _payment_api_call(
        account_id=data["account_id"],
        amount=data["amount"],
        cardholder_name=card["cardholder_name"],
        card_number=card["card_number"],
        cvv=card["cvv"],
        expiry_month=card["expiry_month"],
        expiry_year=card["expiry_year"],
    )

    if result.get("success"):
        txn_id           = result.get("transaction_id", "")
        original_balance = data.get("original_balance", 0.0)
        remaining        = max(0.0, round(original_balance - data["amount"], 2))

        # Advance session state if the session is still active
        sid = data.get("session_id", "")
        if sid in _sessions:
            _sessions[sid].state.mark_completed(txn_id, data["amount"])

        # DocuSign agreement — with full transaction context
        document_service.send_payment_agreement(
            recipient_email=data["recipient_email"],
            recipient_name=data["recipient_name"],
            amount=data["amount"],
            account_id=data["account_id"],
            transaction_id=txn_id,
            remaining_balance=remaining,
        )

        # Receipt email — with remaining balance
        send_payment_receipt(
            to_address=data["recipient_email"],
            recipient_name=data["recipient_name"],
            account_id=data["account_id"],
            amount=data["amount"],
            transaction_id=txn_id,
            remaining_balance=remaining,
        )

        return JSONResponse({"success": True, "transaction_id": txn_id})

    return JSONResponse(
        {"success": False, "error": result.get("error_code", "payment_failed")},
        status_code=422,
    )


# Serve static files — must be mounted last
_static = Path(__file__).parent / "static"
_static.mkdir(exist_ok=True)
app.mount("/", StaticFiles(directory=str(_static), html=True), name="static")
