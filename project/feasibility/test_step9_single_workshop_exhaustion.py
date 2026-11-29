"""Step 9 tests: Exhaust all eligible single workshops before splitting or rejecting."""
from project.contracts.models import Brief, Candidate, Maker
from project.feasibility import assess


def test_single_workshop_exhaustion_picks_capable_higher_unit_price_maker():
    maker_a = Maker(
        maker_id="maker-a-cheap",
        skill="sewing",
        material="cotton",
        evidence_id="ev-a",
        sample="Cotton totes",
        available_units=50,
        unit="bag",
        lead_days=7,
        unit_price_lkr=600,
    )
    maker_b = Maker(
        maker_id="maker-b-capable",
        skill="sewing",
        material="cotton",
        evidence_id="ev-b",
        sample="Cotton totes",
        available_units=100,
        unit="bag",
        lead_days=7,
        unit_price_lkr=650,
    )
    cands = [
        Candidate(maker_id="maker-a-cheap", evidence_ids=["ev-a"], reason="sewing: Cotton totes", missing=[]),
        Candidate(maker_id="maker-b-capable", evidence_ids=["ev-b"], reason="sewing: Cotton totes", missing=[]),
    ]

    # Under divisible=False: must pick maker-b-capable (single, 65,000), NOT falsely fail SHORTFALL
    non_div = assess(
        Brief(idea="100 cotton bags", quantity=100, unit="bag", material="cotton", deadline_days=10, divisible=False),
        cands,
        [maker_a, maker_b],
    )
    assert non_div.status == "feasible"
    assert non_div.plan_type == "single"
    assert [(a.maker_id, a.quantity) for a in non_div.assignments] == [("maker-b-capable", 100)]
    assert non_div.indicative_total_lkr == 65000

    # Under divisible=True: still prefers capable single workshop maker-b-capable over unnecessary 50+50 split
    div = assess(
        Brief(idea="100 cotton bags", quantity=100, unit="bag", material="cotton", deadline_days=10, divisible=True),
        cands,
        [maker_a, maker_b],
    )
    assert div.status == "feasible"
    assert div.plan_type == "single"
    assert [(a.maker_id, a.quantity) for a in div.assignments] == [("maker-b-capable", 100)]
    assert div.indicative_total_lkr == 65000


def test_over_budget_single_allows_cheaper_split_or_reports_over_budget_accurately():
    maker_a = Maker(
        maker_id="cheap-partial-1",
        skill="sewing",
        material="cotton",
        evidence_id="ev-1",
        sample="Totes",
        available_units=50,
        unit="bag",
        lead_days=7,
        unit_price_lkr=500,
    )
    maker_c = Maker(
        maker_id="cheap-partial-2",
        skill="sewing",
        material="cotton",
        evidence_id="ev-3",
        sample="Totes",
        available_units=50,
        unit="bag",
        lead_days=7,
        unit_price_lkr=550,
    )
    maker_b = Maker(
        maker_id="pricey-full",
        skill="sewing",
        material="cotton",
        evidence_id="ev-2",
        sample="Totes",
        available_units=100,
        unit="bag",
        lead_days=7,
        unit_price_lkr=700,
    )
    cands = [
        Candidate(maker_id="cheap-partial-1", evidence_ids=["ev-1"], reason="sewing: Totes", missing=[]),
        Candidate(maker_id="cheap-partial-2", evidence_ids=["ev-3"], reason="sewing: Totes", missing=[]),
        Candidate(maker_id="pricey-full", evidence_ids=["ev-2"], reason="sewing: Totes", missing=[]),
    ]

    # When single is 70,000 (> budget 55,000), divisible split 50@500 + 50@550 = 52,500 succeeds within budget
    split_rescue = assess(
        Brief(idea="100 bags", quantity=100, unit="bag", material="cotton", deadline_days=10, budget_lkr=55000, divisible=True),
        cands,
        [maker_a, maker_c, maker_b],
    )
    assert split_rescue.status == "feasible"
    assert split_rescue.plan_type == "split"
    assert split_rescue.indicative_total_lkr == 52500

    # Under divisible=False, pricey-full CAN satisfy qty=100, so rejection reason is OVER_BUDGET (not SHORTFALL)
    non_div_over_budget = assess(
        Brief(idea="100 bags", quantity=100, unit="bag", material="cotton", deadline_days=10, budget_lkr=55000, divisible=False),
        cands,
        [maker_a, maker_c, maker_b],
    )
    assert non_div_over_budget.status == "infeasible"
    assert non_div_over_budget.plan_type == "single"
    assert non_div_over_budget.indicative_total_lkr == 70000
    assert any(e.code == "OVER_BUDGET" for e in non_div_over_budget.exclusions)


def test_shortfall_reports_gap_against_largest_eligible_workshop():
    small = Maker(
        maker_id="small-40",
        skill="sewing",
        material="cotton",
        evidence_id="e1",
        sample="Bags",
        available_units=40,
        unit="bag",
        lead_days=5,
        unit_price_lkr=500,
    )
    bigger = Maker(
        maker_id="bigger-80",
        skill="sewing",
        material="cotton",
        evidence_id="e2",
        sample="Bags",
        available_units=80,
        unit="bag",
        lead_days=5,
        unit_price_lkr=650,
    )
    cands = [
        Candidate(maker_id="small-40", evidence_ids=["e1"], reason="sewing: Bags", missing=[]),
        Candidate(maker_id="bigger-80", evidence_ids=["e2"], reason="sewing: Bags", missing=[]),
    ]
    res = assess(
        Brief(idea="100 bags", quantity=100, unit="bag", material="cotton", deadline_days=10, divisible=False),
        cands,
        [small, bigger],
    )
    assert res.status == "infeasible"
    assert any(e.code == "SHORTFALL" and e.maker_id == "bigger-80" for e in res.exclusions)
    assert "shortfall of 20 units" in res.reasons[0]
