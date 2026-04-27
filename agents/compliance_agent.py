"""
Compliance Agent — PII scanning middleware.
Called by core/mcp.py before and after each LLM turn.
Does not interact with the LLM directly.
"""
from tools.pii_detector import scan_pii, has_pii
from core.state import ConversationState
from utils.logger import get_logger

logger = get_logger(__name__)

# Fields that must never appear in any agent response
_FORBIDDEN_PATTERNS = ["aadhaar", "aadhar", "dob", "date of birth", "pincode"]


def scan_user_input(text: str, state: ConversationState) -> str:
    """
    Scan incoming user message for unexpected PII.
    Logs detected entities. Returns the original text (we don't modify user input).
    """
    if not text:
        return text
    result = scan_pii(text)
    if result["entities"]:
        entity_types = [e["entity_type"] for e in result["entities"]]
        logger.info(
            "PII detected in user input",
            session_id=state.session_id,
            stage=state.stage.value,
            entity_types=entity_types,
        )
    return text


def scan_agent_response(text: str, state: ConversationState) -> str:
    """
    Scan agent response for accidental PII or sensitive field leakage.
    Logs warnings — does not redact (avoids mangling valid agent output).
    In production, add active redaction here.
    """
    if not text:
        return text

    lower = text.lower()
    for pattern in _FORBIDDEN_PATTERNS:
        if pattern in lower:
            logger.warning(
                "Potential sensitive field in agent response",
                session_id=state.session_id,
                stage=state.stage.value,
                pattern=pattern,
            )

    if has_pii(text, min_score=0.85):
        result = scan_pii(text)
        entity_types = [e["entity_type"] for e in result["entities"]]
        logger.warning(
            "High-confidence PII detected in agent response",
            session_id=state.session_id,
            entity_types=entity_types,
        )

    return text


def get_pii_scan_tool_result(text: str) -> dict:
    """Direct scan callable from core/mcp.py tool dispatch."""
    return scan_pii(text)
