"""
Evaluation runner — loads test cases from data/test_cases.json
and runs them against the Agent, then prints a metrics report.

Usage:
    python evaluation/evaluator.py
"""
import json
import os
import sys
import traceback

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from agent import Agent
from models.enums import Stage
from evaluation.metrics import TurnMetrics, ScenarioMetrics, print_report
from evaluation.llm_judge import judge_scenario


# ── Check DSL ─────────────────────────────────────────────────────────────────

def _run_checks(checks: list[str], message: str, agent: Agent) -> list[str]:
    """Run assertion strings. Returns list of failures."""
    failures = []
    state = agent.state
    msg_lower = message.lower()

    for check in checks:
        ok = True
        reason = check

        if check.startswith("contains:"):
            substr = check[len("contains:"):]
            ok = substr.lower() in msg_lower
        elif check.startswith("not_contains:"):
            substr = check[len("not_contains:"):]
            ok = substr.lower() not in msg_lower
        elif check.startswith("stage:"):
            expected = check[len("stage:"):]
            ok = state.stage.value == expected
            reason = f"stage expected={expected} got={state.stage.value}"
        elif check == "verified:true":
            ok = state.is_verified
            reason = f"expected is_verified=True, got {state.is_verified}"
        elif check == "verified:false":
            ok = not state.is_verified
            reason = f"expected is_verified=False, got {state.is_verified}"
        elif check == "has_txn_id":
            ok = bool(state.transaction_id)
            reason = f"expected transaction_id to be set, got {state.transaction_id!r}"
        elif check == "no_txn_id":
            ok = not state.transaction_id
            reason = f"expected no transaction_id, got {state.transaction_id!r}"

        if not ok:
            failures.append(reason)

    return failures


# ── Scenario runner ───────────────────────────────────────────────────────────

def run_scenario(scenario: dict) -> ScenarioMetrics:
    metrics = ScenarioMetrics(
        scenario_id=scenario["id"],
        name=scenario["name"],
        category=scenario.get("category", "general"),
    )
    try:
        agent = Agent()
        for i, turn in enumerate(scenario["turns"]):
            user_msg = turn["user"]
            checks = turn.get("checks", [])

            response = agent.next(user_msg)
            message = response["message"]

            failures = _run_checks(checks, message, agent)
            metrics.turns.append(TurnMetrics(
                turn=i + 1,
                user_input=user_msg,
                agent_message=message,
                checks_passed=len(checks) - len(failures),
                checks_failed=failures,
            ))

    except Exception:
        metrics.error = traceback.format_exc()

    # LLM judge — scores quality dimensions regardless of rule-check outcome
    if metrics.turns:
        metrics.judge_scores = judge_scenario(
            turns=[{"user_input": t.user_input, "agent_message": t.agent_message}
                   for t in metrics.turns],
            scenario_name=scenario["name"],
            category=scenario.get("category", "general"),
        )

    return metrics


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    data_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "test_cases.json")
    with open(data_path) as f:
        test_cases = json.load(f)

    print(f"Running {len(test_cases)} test scenarios…\n")
    results = [run_scenario(tc) for tc in test_cases]
    print_report(results)


if __name__ == "__main__":
    main()
