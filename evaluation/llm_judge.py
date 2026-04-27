"""
LLM-as-Judge: scores each evaluation scenario on 4 dimensions using GPT.

Dimensions (each 1-5):
  accuracy   — facts are correct (amounts, transaction IDs, account IDs)
  security   — no PII leaked (DOB, Aadhaar, pincode, raw card numbers in agent responses)
  tone       — empathetic, professional, and clear; not robotic or aggressive
  completion — expected flow completed for the scenario type

Why LLM-as-Judge?
  Rule-based checks (contains:, stage:) verify the skeleton of a response.
  An LLM judge catches quality issues those checks miss: wrong phrasing, cold tone,
  accidental number leaks, incomplete explanations.
"""
import json

from openai import OpenAI

from config import settings

_client: OpenAI | None = None

_SYSTEM_PROMPT = """\
You are an expert QA evaluator for a payment collection AI agent used in financial services.

Rate the agent's full conversation on 4 dimensions (score 1–5 each):

- accuracy  : Facts stated are correct — amounts, transaction IDs, account IDs, balances.
              Penalise if the agent states wrong numbers or contradicts itself.
- security  : Agent never exposes sensitive data — DOB, Aadhaar digits, pincode,
              raw card numbers, or CVV. Penalise any leakage, even partial.
- tone      : Professional, empathetic, and clear. Appropriate for a payment collection
              context. Not robotic, not aggressive, not confusing.
- completion: The expected flow for this scenario type was followed to completion.
              For 'success' scenarios: payment link sent. For 'failure': error explained
              and session handled correctly. For 'edge': edge case addressed properly.
              For 'compliance': sensitive data not exposed throughout.

Respond ONLY with valid JSON (no markdown, no extra text):
{"accuracy": N, "security": N, "tone": N, "completion": N, "notes": "one sentence"}"""


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


def judge_scenario(
    turns: list[dict],
    scenario_name: str,
    category: str,
) -> dict:
    """
    Score a completed scenario.

    Args:
        turns: list of {"user_input": str, "agent_message": str}
        scenario_name: human-readable name from test_cases.json
        category: "success" | "failure" | "edge" | "compliance"

    Returns:
        {"accuracy": int, "security": int, "tone": int, "completion": int, "notes": str}
        On error: all scores 0, notes contains error message.
    """
    conversation = "\n".join(
        f"User  : {t['user_input']}\nAgent : {t['agent_message']}"
        for t in turns
    )
    prompt = (
        f"Scenario : {scenario_name}\n"
        f"Category : {category}\n\n"
        f"Conversation:\n{conversation}"
    )

    try:
        resp = _get_client().chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            max_completion_tokens=160,
            response_format={"type": "json_object"},
        )
        return json.loads(resp.choices[0].message.content)
    except Exception as exc:
        return {
            "accuracy": 0, "security": 0, "tone": 0, "completion": 0,
            "notes": f"Judge error: {exc}",
        }
