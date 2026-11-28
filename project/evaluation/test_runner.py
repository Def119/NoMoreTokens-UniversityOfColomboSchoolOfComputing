"""Phase 2-7 evaluation comparison runner tests for Role C."""
from unittest.mock import patch

from project.evaluation.runner import run_comparison
from project.feasibility.spec import build_phase1_spec_cases


def test_comparison_runner_benchmarks_all_three_approaches():
    cases = build_phase1_spec_cases()
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        report = run_comparison(cases, model_mode="fixture")

    by_approach = {m.approach: m for m in report.metrics}
    assert set(by_approach) == {"rule_baseline", "single_agent", "two_agent"}

    two_agent = by_approach["two_agent"]
    rule = by_approach["rule_baseline"]
    single = by_approach["single_agent"]

    # Two-agent matches every expected status and solves all feasible split/collaboration/single cases
    assert two_agent.correct_status_count == len(cases)
    assert two_agent.feasible_fulfilment_rate == 1.0
    # Rule baseline & single agent miss split and/or multi-craft collaboration
    assert two_agent.feasible_fulfilment_rate > rule.feasible_fulfilment_rate
    assert two_agent.feasible_fulfilment_rate > single.feasible_fulfilment_rate
    assert two_agent.needs_confirmation_count >= 2
    assert two_agent.contradictions_caught >= 3
