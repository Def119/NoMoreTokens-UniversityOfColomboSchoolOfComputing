"""Phase 0-2 contract and expected-outcome specification tests for Role C."""
from project.contracts.models import SamplePlan
from project.feasibility.spec import EXAMPLE_PATH, build_phase1_spec_cases


def test_example_json_math_and_contract_fields():
    sample = SamplePlan.model_validate_json(EXAMPLE_PATH.read_bytes())
    assert sample.assessment.status == "feasible"
    assert sample.assessment.plan_type == "split"

    by_id = {m.maker_id: m for m in sample.catalogue}
    total_units = sum(a.quantity or 0 for a in sample.assessment.assignments)
    total_cost = sum(
        (a.quantity or 0) * (by_id[a.maker_id].unit_price_lkr or 0)
        for a in sample.assessment.assignments
    )
    max_lead = max(by_id[a.maker_id].lead_days or 0 for a in sample.assessment.assignments)

    assert total_units == sample.brief.quantity == 200
    assert total_cost == sample.assessment.indicative_total_lkr == 134000
    assert max_lead <= (sample.brief.deadline_days or 0)


def test_phase1_feasibility_specs_cover_split_collab_infeasible_and_unknown():
    cases = build_phase1_spec_cases()
    categories = {c.category for c in cases}
    assert categories == {"single", "split", "collaboration", "infeasible", "unknown"}

    case_ids = [c.case_id for c in cases]
    assert len(case_ids) == len(set(case_ids))

    unknown = next(c for c in cases if c.case_id == "unknown-missing-capacity-and-price")
    assert unknown.expected_status == "needs_confirmation"
    assert unknown.expected_total_lkr is None
    assert unknown.requires_nonempty_gaps is True
