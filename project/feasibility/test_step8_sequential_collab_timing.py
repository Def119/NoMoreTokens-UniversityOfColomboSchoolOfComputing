"""Step 8 tests: Enforce full sequential handoff timing on multi-craft collaborations."""
from project.contracts.models import Brief, Candidate, Maker, OfferingSpec
from project.feasibility import assess


def test_sequential_collaboration_enforces_combined_sum_against_deadline():
    wood_maker = Maker(
        maker_id="panel-wood",
        skill="Woodwork",
        material="wood",
        evidence_id="w-panel",
        sample="Wooden sign panel",
        available_units=10,
        unit="piece",
        lead_days=6,
        unit_price_lkr=8000,
    )
    paint_maker = Maker(
        maker_id="panel-paint",
        skill="Painting",
        material="acrylic",
        evidence_id="w-paint",
        sample="Hand-painted panel finish",
        available_units=10,
        unit="piece",
        lead_days=6,
        unit_price_lkr=5000,
    )
    cands = [
        Candidate(maker_id="panel-wood", evidence_ids=["w-panel"], reason="Woodwork: Wooden sign panel", missing=[]),
        Candidate(maker_id="panel-paint", evidence_ids=["w-paint"], reason="Painting: Hand-painted panel finish", missing=[]),
    ]

    # 6d build + 6d paint = 12d sequential > 10d deadline -> must be infeasible (DEADLINE_EXCEEDED)
    tight = assess(
        Brief(idea="Painted wooden panel", deadline_days=10, budget_lkr=20000),
        cands,
        [wood_maker, paint_maker],
    )
    assert tight.status == "infeasible"
    assert tight.plan_type == "collaboration"
    assert any(e.code == "DEADLINE_EXCEEDED" for e in tight.exclusions)
    assert "12" in tight.reasons[0]

    # Same stages under 14d deadline stay feasible (6d + 6d = 12d <= 14d)
    feasible = assess(
        Brief(idea="Painted wooden panel", deadline_days=14, budget_lkr=20000),
        cands,
        [wood_maker, paint_maker],
    )
    assert feasible.status == "feasible"
    assert feasible.plan_type == "collaboration"
    assert "sequential handoff 12d" in feasible.reasons[0]

    # Explicit parallel_stages=True allows 10d deadline because parallel max is 6d <= 10d
    parallel = assess(
        Brief(idea="Painted wooden panel", deadline_days=10, budget_lkr=20000, parallel_stages=True),
        cands,
        [wood_maker, paint_maker],
    )
    assert parallel.status == "feasible"
    assert parallel.plan_type == "collaboration"


def test_sequential_custom_est_collaboration_propagates_summed_ranges():
    wood_maker = Maker(
        maker_id="est-wood",
        skill="Woodwork",
        material="wood",
        evidence_id="w1",
        sample="Panel",
        available_units=5,
        unit="piece",
        lead_days=6,
        unit_price_lkr=9000,
    )
    paint_maker = Maker(
        maker_id="est-paint",
        skill="Painting",
        material="acrylic",
        evidence_id="p1",
        sample="Finish",
        available_units=5,
        unit="piece",
        lead_days=6,
        unit_price_lkr=6000,
    )
    offerings = [
        OfferingSpec(
            offering_id="off-w",
            maker_id="est-wood",
            title="Custom panel (4-8d est)",
            offering_kind="custom_est",
            skill="Woodwork",
            material="wood",
            unit="piece",
            available_units=5,
            lead_days_min=4,
            lead_days_max=8,
            unit_price_lkr=9000,
        ),
        OfferingSpec(
            offering_id="off-p",
            maker_id="est-paint",
            title="Custom paint (4-8d est)",
            offering_kind="custom_est",
            skill="Painting",
            material="acrylic",
            unit="piece",
            available_units=5,
            lead_days_min=4,
            lead_days_max=8,
            unit_price_lkr=6000,
        ),
    ]
    cands = [
        Candidate(maker_id="est-wood", evidence_ids=["w1"], reason="Woodwork: Panel", missing=[]),
        Candidate(maker_id="est-paint", evidence_ids=["p1"], reason="Painting: Finish", missing=[]),
    ]

    # est_min_sum = 8, est_max_sum = 16
    # Deadline 7 < 8 -> infeasible DEADLINE_EXCEEDED
    too_soon = assess(
        Brief(idea="Custom painted panel", deadline_days=7, budget_lkr=25000),
        cands,
        [wood_maker, paint_maker],
        offerings=offerings,
    )
    assert too_soon.status == "infeasible"
    assert too_soon.estimated_days_range == (8, 16)
    assert any(e.code == "DEADLINE_EXCEEDED" for e in too_soon.exclusions)

    # Deadline 12 falls in [8, 16] -> needs_confirmation with full summed range
    overlap = assess(
        Brief(idea="Custom painted panel", deadline_days=12, budget_lkr=25000),
        cands,
        [wood_maker, paint_maker],
        offerings=offerings,
    )
    assert overlap.status == "needs_confirmation"
    assert overlap.estimated_days_range == (8, 16)

    # Deadline 18 >= 16 -> feasible with full summed range (8, 16)
    comfortable = assess(
        Brief(idea="Custom painted panel", deadline_days=18, budget_lkr=25000),
        cands,
        [wood_maker, paint_maker],
        offerings=offerings,
    )
    assert comfortable.status == "feasible"
    assert comfortable.estimated_days_range == (8, 16)
