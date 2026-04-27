"""
Metrics computation for evaluation results.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TurnMetrics:
    turn: int
    user_input: str
    agent_message: str
    checks_passed: int
    checks_failed: list[str]

    @property
    def passed(self) -> bool:
        return len(self.checks_failed) == 0


@dataclass
class ScenarioMetrics:
    scenario_id: str
    name: str
    category: str
    turns: list[TurnMetrics] = field(default_factory=list)
    error: Optional[str] = None
    judge_scores: Optional[dict] = None  # set by LLM judge after scenario run

    @property
    def passed(self) -> bool:
        if self.error:
            return False
        return all(t.passed for t in self.turns)

    @property
    def total_checks(self) -> int:
        return sum(t.checks_passed + len(t.checks_failed) for t in self.turns)

    @property
    def passed_checks(self) -> int:
        return sum(t.checks_passed for t in self.turns)


def compute_summary(results: list[ScenarioMetrics]) -> dict:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    by_category: dict[str, dict] = {}

    for r in results:
        cat = r.category
        if cat not in by_category:
            by_category[cat] = {"total": 0, "passed": 0}
        by_category[cat]["total"] += 1
        if r.passed:
            by_category[cat]["passed"] += 1

    total_checks = sum(r.total_checks for r in results)
    passed_checks = sum(r.passed_checks for r in results)

    # LLM judge averages (only for scenarios that were judged)
    judged = [r for r in results if r.judge_scores]
    judge_avg: dict[str, float] = {}
    if judged:
        for dim in ("accuracy", "security", "tone", "completion"):
            scores = [r.judge_scores[dim] for r in judged if dim in (r.judge_scores or {})]
            judge_avg[dim] = round(sum(scores) / len(scores), 2) if scores else 0.0

    return {
        "scenarios_total":    total,
        "scenarios_passed":   passed,
        "scenario_pass_rate": f"{100 * passed // total}%" if total else "N/A",
        "checks_total":       total_checks,
        "checks_passed":      passed_checks,
        "check_pass_rate":    f"{100 * passed_checks // total_checks}%" if total_checks else "N/A",
        "by_category":        by_category,
        "judge_averages":     judge_avg,
    }


def print_report(results: list[ScenarioMetrics]) -> None:
    summary = compute_summary(results)
    width = 68

    print("\n" + "=" * width)
    print(f"  EVALUATION REPORT  |  {summary['scenarios_passed']}/{summary['scenarios_total']} scenarios passed  ({summary['scenario_pass_rate']})")
    print("=" * width)

    for r in results:
        status = "PASS" if r.passed else "FAIL"
        print(f"\n[{status}] [{r.scenario_id}] {r.name}")
        if r.error:
            print(f"       ERROR: {r.error[:200]}")
            continue
        for t in r.turns:
            ok = "ok" if t.passed else "FAIL"
            user_short = t.user_input[:55] + ("…" if len(t.user_input) > 55 else "")
            agent_short = t.agent_message[:80] + ("…" if len(t.agent_message) > 80 else "")
            print(f"  T{t.turn:02d} [{ok}] You  : {user_short!r}")
            print(f"          Agent: {agent_short!r}")
            for fail in t.checks_failed:
                print(f"          [FAIL] {fail}")

    print("\n" + "-" * width)
    print("  By category:")
    for cat, stats in summary["by_category"].items():
        pct = 100 * stats["passed"] // stats["total"] if stats["total"] else 0
        print(f"    {cat:<15} {stats['passed']}/{stats['total']} ({pct}%)")
    print(f"\n  Check pass rate : {summary['checks_passed']}/{summary['checks_total']} ({summary['check_pass_rate']})")

    if summary.get("judge_averages"):
        j = summary["judge_averages"]
        print("\n  LLM Judge averages (1–5):")
        print(f"    Accuracy   {j.get('accuracy',0):.2f}   Security   {j.get('security',0):.2f}")
        print(f"    Tone       {j.get('tone',0):.2f}   Completion {j.get('completion',0):.2f}")

        # Per-scenario judge scores
        print("\n  Per-scenario judge scores:")
        for r in results:
            if r.judge_scores:
                js = r.judge_scores
                print(f"    [{r.scenario_id}] acc={js.get('accuracy',0)} sec={js.get('security',0)} "
                      f"tone={js.get('tone',0)} comp={js.get('completion',0)}  "
                      f"— {js.get('notes','')[:60]}")

    print("=" * width + "\n")
