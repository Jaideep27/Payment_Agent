"""
Payment Collection AI Agent
============================
Required evaluator interface:

    agent = Agent()
    result = agent.next("Hello")   # → {"message": str}

This file is intentionally thin — all logic lives in core/mcp.py.
"""
from core.state import ConversationState
from core.mcp import MCPOrchestrator
from models.enums import Stage


class Agent:
    """
    End-to-end payment collection agent.

    Maintains all conversation state internally between next() calls.
    Each call to next() represents exactly one conversation turn.
    """

    def __init__(self):
        self.state = ConversationState()
        self._orchestrator = MCPOrchestrator(self.state)

    def initialize(self) -> dict:
        """Generate the opening greeting (no user message in history)."""
        return {"message": self._orchestrator.initialize()}

    def next(self, user_input: str) -> dict:
        """
        Process one turn of the conversation.

        Args:
            user_input: The user's message as a plain string.

        Returns:
            {"message": str}  — the agent's response to display to the user.
        """
        if self.state.stage == Stage.CLOSED:
            return {"message": "This session has ended. Please start a new conversation."}

        message = self._orchestrator.run(user_input)
        return {"message": message}
