"""Step 7 tests: Frozen 30-case snapshot, NER+TF-IDF baseline, Single-Prompt Gemini replay, and 4-way metrics."""
from unittest.mock import patch

from project.evaluation.frozen_snapshot import load_frozen_snapshot
from project.evaluation.runner import format_markdown_report, run_four_way_evaluation
from project.evaluation.single_prompt_gemini import load_replay_cache


def test_step7_four_way_evaluation_on_30_frozen_cases():
    snap = load_frozen_snapshot()
    assert len(snap.cases) == 30
    replay = load_replay_cache()
    assert len(replay) == 30

    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        report = run_four_way_evaluation(snap.cases, use_replay=True, model_mode="fixture")

    by_app = {m.approach: m for m in report.metrics}
    assert set(by_app) == {
        "rule_baseline",
        "ner_tfidf_cosine",
        "single_prompt_gemini",
        "langgraph_3_agent",
    }

    lg = by_app["langgraph_3_agent"]
    ner = by_app["ner_tfidf_cosine"]
    rule = by_app["rule_baseline"]

    # LangGraph 3-Agent achieves 100% status accuracy, 100% safety, 100% citation precision, and beats baselines
    assert lg.total_cases == 30
    assert lg.correct_status_count == 30
    assert lg.false_feasible_safety_rate == 1.0
    assert lg.feasible_fulfilment_rate == 1.0
    assert lg.citation_precision == 1.0
    assert lg.feasible_fulfilment_rate > rule.feasible_fulfilment_rate
    assert lg.feasible_fulfilment_rate > ner.feasible_fulfilment_rate

    # Verify NER+TF-IDF falls into the wooden substrate trap & ignores 'no resin' negation
    ner_outcomes = {o.case_id: o for o in report.details["ner_tfidf_cosine"]}
    assert ner_outcomes["substrate-trap-painted-wood-shelf"].assigned_makers == ["paint"]
    assert ner_outcomes["exclusion-no-resin-sculpture"].actual_status == "feasible"

    lg_outcomes = {o.case_id: o for o in report.details["langgraph_3_agent"]}
    assert lg_outcomes["substrate-trap-painted-wood-shelf"].assigned_makers == ["wood"]
    assert lg_outcomes["exclusion-no-resin-sculpture"].actual_status == "infeasible"
    assert lg_outcomes["cloned-history-award-tiebreaker"].assigned_makers == ["clone-award-pro"]
    assert lg_outcomes["rate-100-per-day-10d-batch"].assigned_makers == ["fast-sew"]

    md = format_markdown_report(report)
    assert "langgraph_3_agent" in md
    assert "ner_tfidf_cosine" in md
