"""Phase 2-7 deterministic feasibility tests for Role C."""
import pytest

from project.contracts.models import Brief, Candidate, Maker
from project.feasibility import assess
from project.feasibility.spec import build_phase1_spec_cases


@pytest.mark.parametrize("case", build_phase1_spec_cases(), ids=lambda c: c.case_id)
def test_assess_matches_all_phase1_specifications(case):
    result = assess(case.brief, case.candidates, case.catalogue)
    assert result.status == case.expected_status
    assert result.plan_type == case.expected_plan_type
    assert result.indicative_total_lkr == case.expected_total_lkr
    assert [(a.maker_id, a.quantity) for a in result.assignments] == [
        (a.maker_id, a.quantity) for a in case.expected_assignments
    ]
    if case.requires_nonempty_gaps:
        assert result.gaps
    if case.requires_nonempty_reasons:
        assert result.reasons


def test_missing_price_only_yields_needs_confirmation_without_fabricated_total():
    brief = Brief(idea="50 cotton bags", quantity=50, unit="bag", material="cotton", deadline_days=14)
    catalogue = [
        Maker(
            maker_id="m-noprice",
            skill="sewing",
            material="cotton",
            evidence_id="w1",
            sample="Cotton bags",
            available_units=100,
            unit="bag",
            lead_days=10,
            unit_price_lkr=None,
        )
    ]
    cands = [Candidate(maker_id="m-noprice", evidence_ids=["w1"], reason="Sewing", missing=["indicative unit price"])]
    res = assess(brief, cands, catalogue)
    assert res.status == "needs_confirmation"
    assert res.indicative_total_lkr is None
    assert any("indicative price" in g.lower() for g in res.gaps)


def test_missing_capacity_only_yields_needs_confirmation():
    brief = Brief(idea="50 cotton bags", quantity=50, unit="bag", material="cotton", deadline_days=14)
    catalogue = [
        Maker(
            maker_id="m-nocap",
            skill="sewing",
            material="cotton",
            evidence_id="w1",
            sample="Cotton bags",
            available_units=None,
            unit="bag",
            lead_days=10,
            unit_price_lkr=650,
        )
    ]
    cands = [Candidate(maker_id="m-nocap", evidence_ids=["w1"], reason="Sewing", missing=["available capacity"])]
    res = assess(brief, cands, catalogue)
    assert res.status == "needs_confirmation"
    assert res.indicative_total_lkr is None
    assert any("available capacity" in g.lower() for g in res.gaps)


def test_split_selects_cheapest_compatible_pair_among_three_workshops():
    brief = Brief(
        idea="200 cotton bags",
        quantity=200,
        unit="bag",
        material="cotton",
        deadline_days=14,
        budget_lkr=150000,
        divisible=True,
    )
    catalogue = [
        Maker(
            maker_id="m1", skill="sewing", material="cotton", evidence_id="w1",
            sample="Bags", available_units=50, unit="bag", lead_days=10, unit_price_lkr=600,
        ),
        Maker(
            maker_id="m2", skill="sewing", material="cotton", evidence_id="w2",
            sample="Bags", available_units=60, unit="bag", lead_days=10, unit_price_lkr=650,
        ),
        Maker(
            maker_id="m3", skill="sewing", material="cotton", evidence_id="w3",
            sample="Bags", available_units=150, unit="bag", lead_days=12, unit_price_lkr=700,
        ),
    ]
    cands = [
        Candidate(maker_id="m1", evidence_ids=["w1"], reason="Sewing", missing=[]),
        Candidate(maker_id="m2", evidence_ids=["w2"], reason="Sewing", missing=[]),
        Candidate(maker_id="m3", evidence_ids=["w3"], reason="Sewing", missing=[]),
    ]
    res = assess(brief, cands, catalogue)
    assert res.status == "feasible"
    assert res.plan_type == "split"
    assert {(a.maker_id, a.quantity) for a in res.assignments} == {("m1", 50), ("m3", 150)}
    assert res.indicative_total_lkr == 135000


def test_over_budget_split_is_flagged_infeasible_with_exact_cost():
    brief = Brief(
        idea="200 cotton bags",
        quantity=200,
        unit="bag",
        material="cotton",
        deadline_days=14,
        budget_lkr=130000,
        divisible=True,
    )
    catalogue = [
        Maker(
            maker_id="maker-x", skill="sewing", material="cotton", evidence_id="sample-x",
            sample="Cotton tote batch", available_units=120, unit="bag", lead_days=12, unit_price_lkr=650,
        ),
        Maker(
            maker_id="maker-y", skill="sewing", material="cotton", evidence_id="sample-y",
            sample="Cotton bags", available_units=80, unit="bag", lead_days=14, unit_price_lkr=700,
        ),
    ]
    cands = [
        Candidate(maker_id="maker-x", evidence_ids=["sample-x"], reason="Sewing", missing=[]),
        Candidate(maker_id="maker-y", evidence_ids=["sample-y"], reason="Sewing", missing=[]),
    ]
    res = assess(brief, cands, catalogue)
    assert res.status == "infeasible"
    assert res.plan_type == "split"
    assert res.indicative_total_lkr == 134000
