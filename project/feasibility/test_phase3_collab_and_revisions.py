"""Phase 7-11 tests for revision reasons, collaboration sequencing/timing, and baseline."""
from project.contracts.models import Brief, Candidate, Maker
from project.discovery.catalogue import load_pilot_catalogue, to_contract_makers
from project.evaluation.baseline import run_rule_baseline
from project.evaluation.scenarios import build_evaluation_suite
from project.feasibility import assess, assess_with_revision


def test_assess_with_revision_returns_reasons_and_final_statuses():
    makers = to_contract_makers(load_pilot_catalogue())
    cands = [
        Candidate(maker_id="maker-x", evidence_ids=["sample-x"], reason="Sewing: Cotton tote bag", missing=[]),
    ]
    outcome = assess_with_revision(
        Brief(idea="200 cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14),
        cands,
        makers,
    )
    assert outcome.final_status == "infeasible"
    assert outcome.revision_reason is not None
    assert "shortfall of 80" in outcome.revision_reason.lower()


def test_complementary_craft_sequence_and_timing_checks():
    makers = to_contract_makers(load_pilot_catalogue())
    cands = [
        Candidate(maker_id="forge", evidence_ids=["frame"], reason="Metal fabrication: Steel display frame", missing=[]),
        Candidate(maker_id="wood", evidence_ids=["shelf"], reason="Woodworking: Café wall shelving", missing=[]),
        Candidate(maker_id="cast", evidence_ids=["inlay"], reason="Resin casting: Translucent river inlay", missing=[]),
    ]
    # 10 + 10 + 14 = 34d sequential exceeds 14d deadline -> must fail DEADLINE_EXCEEDED
    too_short = assess(
        Brief(idea="Steel wood and resin sculpture", deadline_days=14, budget_lkr=60000),
        cands,
        makers,
    )
    assert too_short.status == "infeasible"
    assert any(e.code == "DEADLINE_EXCEEDED" for e in too_short.exclusions)

    ok = assess(
        Brief(idea="Steel wood and resin sculpture", deadline_days=35, budget_lkr=60000),
        cands,
        makers,
    )
    assert ok.status == "feasible"
    assert ok.plan_type == "collaboration"
    assert ok.indicative_total_lkr == 55000
    assert [a.maker_id for a in ok.assignments] == ["forge", "wood", "cast"]
    assert "Sequence:" in ok.reasons[0]
    assert "sequential handoff 34d" in ok.reasons[0]

    # Insufficient capacity across one collaboration partner (paint has 5, requested 8)
    cap_fail = assess(
        Brief(idea="8 painted wooden displays", quantity=8, deadline_days=14, budget_lkr=300000),
        [
            Candidate(maker_id="wood", evidence_ids=["shelf"], reason="Woodworking: Café wall shelving", missing=[]),
            Candidate(maker_id="paint", evidence_ids=["mural"], reason="Painting: Botanical wall mural", missing=[]),
        ],
        makers,
    )
    assert cap_fail.status == "infeasible"
    assert "paint" in cap_fail.reasons[0]


def test_evaluation_suite_has_30_cases_and_rule_baseline_runs_cleanly():
    suite = build_evaluation_suite()
    assert len(suite) == 30
    assert len({c.case_id for c in suite}) == 30

    for case in suite:
        cands, assessment, revs = run_rule_baseline(case.brief, case.catalogue)
        assert revs == 0
        assert assessment.status in {"feasible", "infeasible"}
        assert len(cands) <= 3
