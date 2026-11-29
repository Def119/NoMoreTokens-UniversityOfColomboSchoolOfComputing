"""Step 13 tests: Controlled multi-agent ablation study proving marginal component value."""
from unittest.mock import patch

from project.evaluation.runner import format_ablation_report, run_ablation_study
from project.evaluation.scenarios import build_ablation_suite


def test_step13_controlled_ablation_proves_marginal_component_value():
    suite = build_ablation_suite()
    assert len(suite) == 34

    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        report = run_ablation_study(suite)

    by_mode = {m.approach: m for m in report.metrics}
    assert set(by_mode) == {
        "ablation_no_agent1_alignment",
        "ablation_no_agent3_solver",
        "ablation_no_revision_loop",
        "langgraph_3_agent_full",
    }

    full = by_mode["langgraph_3_agent_full"]
    no_a1 = by_mode["ablation_no_agent1_alignment"]
    no_a3 = by_mode["ablation_no_agent3_solver"]
    no_rev = by_mode["ablation_no_revision_loop"]

    # Complete 3-agent LangGraph system passes all 34 cases with positive revision recovery
    assert full.correct_status_count == full.total_cases == 34
    assert full.false_feasible_safety_rate == 1.0
    assert full.cloned_tiebreaker_top1_rate == 1.0
    assert full.revision_recovery_rate > 0.0
    assert full.revisions_recovered >= 3

    # Each ablated component produces a measurable, non-zero drop on its targeted metric class
    assert no_a1.delta_cloned_tiebreaker_rank < 0.0
    assert no_a3.delta_safety_rate < 0.0
    assert no_a3.delta_status_acc < 0.0
    assert no_rev.delta_rev_recovery_rate < 0.0
    assert no_rev.delta_status_acc < 0.0
    assert no_rev.revisions_recovered == 0

    # Verify the Pass-2 recovery cases fail without retry and succeed in full system
    no_rev_out = {o.case_id: o for o in report.details["ablation_no_revision_loop"]}
    full_out = {o.case_id: o for o in report.details["langgraph_3_agent_full"]}
    for cid in (
        "ablation-recovery-over-budget-boutique",
        "ablation-recovery-shortfall-overflow",
        "ablation-recovery-booked-slot-shortfall",
    ):
        assert no_rev_out[cid].actual_status == "infeasible"
        assert full_out[cid].actual_status == "feasible"

    table = format_ablation_report(report)
    assert "ablation_no_agent1_alignment" in table
    assert "ablation_no_agent3_solver" in table
    assert "ablation_no_revision_loop" in table
    assert "langgraph_3_agent_full" in table
