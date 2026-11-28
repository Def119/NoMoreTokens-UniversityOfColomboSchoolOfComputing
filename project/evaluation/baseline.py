"""Simple rule-based baseline supplier selector for Role C evaluation."""
from project.contracts.models import Assessment, Assignment, Brief, Candidate, Maker


def run_rule_baseline(brief: Brief, catalogue: list[Maker]) -> tuple[list[Candidate], Assessment, int]:
    """Cheapest single-supplier rule baseline (no splits, no collaboration, no revisions)."""
    qty = brief.quantity or 1
    eligible = [
        m for m in catalogue
        if (not brief.material or not m.material or brief.material.casefold() in m.material.casefold())
        and (not brief.unit or brief.unit.casefold() == m.unit.casefold())
        and (brief.deadline_days is None or (m.lead_days is not None and m.lead_days <= brief.deadline_days))
        and m.unit_price_lkr is not None
        and m.available_units is not None
        and m.available_units >= qty
    ]
    eligible.sort(key=lambda m: (m.unit_price_lkr or 0, m.maker_id))
    cands = [
        Candidate(maker_id=m.maker_id, evidence_ids=[m.evidence_id], reason=m.sample, missing=[])
        for m in eligible[:3]
    ]
    if not eligible:
        return cands, Assessment(
            status="infeasible",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Rule baseline found no single supplier meeting all constraints."],
            gaps=[],
        ), 0

    best = eligible[0]
    total = qty * (best.unit_price_lkr or 0)
    if brief.budget_lkr is not None and total > brief.budget_lkr:
        return cands, Assessment(
            status="infeasible",
            plan_type="single",
            assignments=[Assignment(maker_id=best.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=["Rule baseline exceeded budget."],
            gaps=[],
        ), 0

    return cands, Assessment(
        status="feasible",
        plan_type="single",
        assignments=[Assignment(maker_id=best.maker_id, quantity=qty)],
        indicative_total_lkr=total,
        reasons=["Cheapest single eligible supplier."],
        gaps=[],
    ), 0
