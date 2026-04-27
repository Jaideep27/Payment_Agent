"""
Router — maps the current conversation stage to the appropriate agent.
Each agent provides a specialised system prompt and a restricted set of tools.
"""
from models.enums import Stage
from agents.conversation_agent import ConversationAgent
from agents.verification_agent import VerificationAgent
from agents.payment_agent import PaymentAgent

_conversation = ConversationAgent()
_verification = VerificationAgent()
_payment = PaymentAgent()


def get_agent(stage: Stage):
    """Return the agent responsible for the given stage."""
    if stage in (Stage.GREETING, Stage.COMPLETED, Stage.LOCKED, Stage.CLOSED):
        return _conversation
    if stage == Stage.IDENTITY_VERIFICATION:
        return _verification
    if stage == Stage.PAYMENT:
        return _payment
    return _conversation  # safe default
