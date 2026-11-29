"""Step 4 tests: Rate capacity math, custom_est lead-time ranges, multi-pathway assessment, and structured rejections."""
from unittest.mock import patch

from project.contracts.models import Brief, Candidate, Maker, OfferingSpec
from project.discovery.catalogue import to_contract_makers
from project.discovery.discover_agent import discover
from project.feasibility.assess_agent import assess, assess_with_revision


def test_rate_capacity_100_per_day_for_10_days_equals_1000_and_tight_deadline_triggers_shortfall():
    maker = Maker(
        maker_id="fast-sew",
        skill="sewing",
        material="cotton",
        evidence_id="w1",
        sample="Cotton tote batch",
        available_units=None,
        unit="bag",
        lead_days=None,
        unit_price_lkr=500,
    )
    offering = OfferingSpec(
        offering_id="off-fast-rate",
        maker_id="fast-sew",
        title="100 tote bags / day batch sewing",
        offering_kind="rate",
        skill="sewing",
        material="cotton",
        unit="bag",
        daily_rate=100,
        available_units=None,
        lead_days_min=2,
        lead_days_max=12,
        unit_price_lkr=500,
    )
    cand = Candidate(maker_id="fast-sew", evidence_ids=["w1"], reason="Sewing: batch totes", missing=[])

    ok = assess(
        Brief(idea="1000 cotton tote bags", quantity=1000, unit="bag", material="cotton", deadline_days=10, budget_lkr=600000),
        [cand],
        [maker],
        offerings=[offering],
    )
    assert ok.status == "feasible"
    assert ok.plan_type == "single"
    assert ok.assignments[0].quantity == 1000
    assert ok.indicative_total_lkr == 500000

    # At 5 days, 100/day = 500 max capacity < 1000 -> infeasible with structured SHORTFALL
    tight = assess_with_revision(
        Brief(idea="1000 cotton tote bags", quantity=1000, unit="bag", material="cotton", deadline_days=5, budget_lkr=600000),
        [cand],
        [maker],
        offerings=[offering],
    )
    assert tight.assessment.status == "infeasible"
    assert any(e.code == "SHORTFALL" for e in tight.assessment.exclusions)
    assert tight.revision_reason and "SHORTFALL" in tight.revision_reason


def test_rate_capacity_divisible_split_across_two_rate_workshops():
    m1 = Maker(maker_id="rate-a", skill="sewing", material="cotton", evidence_id="w1", sample="Tote", available_units=None, unit="bag", lead_days=None, unit_price_lkr=500)
    m2 = Maker(maker_id="rate-b", skill="sewing", material="cotton", evidence_id="w2", sample="Tote", available_units=None, unit="bag", lead_days=None, unit_price_lkr=550)
    offerings = [
        OfferingSpec(offering_id="oa", maker_id="rate-a", title="60/day", offering_kind="rate", skill="sewing", material="cotton", unit="bag", daily_rate=60, unit_price_lkr=500),
        OfferingSpec(offering_id="ob", maker_id="rate-b", title="50/day", offering_kind="rate", skill="sewing", material="cotton", unit="bag", daily_rate=50, unit_price_lkr=550),
    ]
    cands = [
        Candidate(maker_id="rate-a", evidence_ids=["w1"], reason="Sewing: Tote", missing=[]),
        Candidate(maker_id="rate-b", evidence_ids=["w2"], reason="Sewing: Tote", missing=[]),
    ]
    res = assess(
        Brief(idea="1000 cotton bags", quantity=1000, unit="bag", material="cotton", deadline_days=10, divisible=True),
        cands,
        [m1, m2],
        offerings=offerings,
    )
    assert res.status == "feasible"
    assert res.plan_type == "split"
    assert {a.maker_id: a.quantity for a in res.assignments} == {"rate-a": 600, "rate-b": 400}
    assert res.indicative_total_lkr == 600 * 500 + 400 * 550


def test_custom_est_lead_time_range_propagation_and_deadline_boundaries():
    maker = Maker(maker_id="bespoke", skill="Woodwork", material="wood", evidence_id="w1", sample="Award plinth", available_units=10, unit="piece", lead_days=10, unit_price_lkr=12000)
    offering = OfferingSpec(
        offering_id="off-bespoke",
        maker_id="bespoke",
        title="Bespoke plinths (7-14d est)",
        offering_kind="custom_est",
        skill="Woodwork",
        material="wood",
        unit="piece",
        available_units=10,
        lead_days_min=7,
        lead_days_max=14,
        unit_price_lkr=12000,
    )
    cand = Candidate(maker_id="bespoke", evidence_ids=["w1"], reason="Woodwork: Award plinth", missing=[])

    safe = assess(Brief(idea="1 plinth", quantity=1, unit="piece", deadline_days=16, budget_lkr=20000), [cand], [maker], offerings=[offering])
    assert safe.status == "feasible"
    assert safe.is_estimated is True
    assert safe.estimated_days_range == (7, 14)

    overlap = assess(Brief(idea="1 plinth", quantity=1, unit="piece", deadline_days=10, budget_lkr=20000), [cand], [maker], offerings=[offering])
    assert overlap.status == "needs_confirmation"
    assert overlap.is_estimated is True
    assert overlap.estimated_days_range == (7, 14)

    too_fast = assess(Brief(idea="1 plinth", quantity=1, unit="piece", deadline_days=5, budget_lkr=20000), [cand], [maker], offerings=[offering])
    assert too_fast.status == "infeasible"
    assert any(e.code == "DEADLINE_EXCEEDED" for e in too_fast.exclusions)


def test_multi_pathway_assessment_evaluates_selectable_options_for_shiny_award():
    catalogue = to_contract_makers()
    brief = Brief(idea="I want a custom made shiny award", budget_lkr=50000, deadline_days=15)
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        disc = discover(brief, catalogue)
    res = assess(brief, disc.candidates, catalogue, pathways=disc.pathways)

    assert res.selected_pathway_id is not None
    assert len(res.selectable_options) == len(disc.pathways)
    feasible_opts = [o for o in res.selectable_options if o["status"] == "feasible"]
    partial_opts = [o for o in res.selectable_options if o["uncovered_skills"]]
    assert feasible_opts, "Expected at least one feasible award pathway"
    assert partial_opts, "Expected acrylic option to honestly flag missing acrylic fabrication workshop"


def test_missing_custom_est_fields_never_fabricate_totals():
    maker = Maker(maker_id="unknown-m", skill="sewing", material="cotton", evidence_id="w1", sample="Pouches", available_units=None, unit="bag", lead_days=None, unit_price_lkr=None)
    offering = OfferingSpec(
        offering_id="off-u", maker_id="unknown-m", title="Custom pouches", offering_kind="custom_est",
        skill="sewing", material="cotton", unit="bag", available_units=None, lead_days_min=7, lead_days_max=18, unit_price_lkr=None,
    )
    cand = Candidate(maker_id="unknown-m", evidence_ids=["w1"], reason="Sewing: Pouches", missing=["available capacity", "indicative unit price", "lead time"])
    res = assess(Brief(idea="50 cotton pouches", quantity=50, unit="bag"), [cand], [maker], offerings=[offering])
    assert res.status == "needs_confirmation"
    assert res.indicative_total_lkr is None
    assert any(e.code == "MISSING_INFO" for e in res.exclusions)
