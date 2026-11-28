"""Evaluation comparison runner comparing rule baseline, single-agent, and two-agent."""
import time
from typing import Literal
from pydantic import BaseModel, Field

from project.contracts.models import Assessment, Assignment, Brief, Candidate, Maker
from project.discovery import discover, recheck_split
from project.evaluation.baseline import run_rule_baseline
from project.feasibility import assess
from project.feasibility.spec import FeasibilityCase


class ApproachMetrics(BaseModel):
    approach: Literal["rule_baseline", "single_agent", "two_agent"]
    total_cases: int
    correct_status_count: int
    qualified_match_rate: float
    feasible_fulfilment_rate: float
    avg_indicative_cost_lkr: float | None
    fair_exposure_unique_makers: int
    contradictions_caught: int
    revisions_triggered: int
    needs_confirmation_count: int
    latency_ms: float
    model_mode: str


class CaseOutcome(BaseModel):
    case_id: str
    expected_status: str
    actual_status: str
    actual_plan_type: str | None
    indicative_total_lkr: int | None
    assigned_makers: list[str] = Field(default_factory=list)


class ComparisonReport(BaseModel):
    metrics: list[ApproachMetrics]
    details: dict[str, list[CaseOutcome]]


def _run_single_agent(brief: Brief, catalogue: list[Maker]) -> tuple[list[Candidate], Assessment, int]:
    """Single-pass discovery + greedy single-supplier check (no revision or split recheck)."""
    disc = discover(brief, catalogue, None)
    if not disc.candidates:
        return [], Assessment(
            status="needs_confirmation" if disc.questions else "infeasible",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=disc.questions or ["No candidates found."],
            gaps=[],
        ), 0
    by_id = {m.maker_id: m for m in catalogue}
    top = by_id.get(disc.candidates[0].maker_id)
    qty = brief.quantity or 1
    if top is None or top.available_units is None or top.unit_price_lkr is None or top.lead_days is None:
        return disc.candidates[:3], Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Top candidate missing capacity, price, or lead time."],
            gaps=["Confirm top candidate terms."],
        ), 0
    if top.available_units < qty:
        return disc.candidates[:3], Assessment(
            status="infeasible",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Top candidate cannot satisfy full quantity without split loop."],
            gaps=[],
        ), 0
    total = qty * top.unit_price_lkr
    if brief.budget_lkr is not None and total > brief.budget_lkr:
        return disc.candidates[:3], Assessment(
            status="infeasible",
            plan_type="single",
            assignments=[Assignment(maker_id=top.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=["Single-agent top choice exceeds budget."],
            gaps=[],
        ), 0
    return disc.candidates[:3], Assessment(
        status="feasible",
        plan_type="single",
        assignments=[Assignment(maker_id=top.maker_id, quantity=qty)],
        indicative_total_lkr=total,
        reasons=["Top candidate satisfies request."],
        gaps=[],
    ), 0


def _apply_uncovered_exclusions(assessment: Assessment, questions: list[str]) -> Assessment:
    uncovered = [q for q in questions if q.startswith("Uncovered task ") and "excluded (" in q]
    if uncovered and assessment.status == "feasible":
        return assessment.model_copy(
            update={
                "status": "infeasible",
                "reasons": [*assessment.reasons, *uncovered],
            }
        )
    return assessment


def _run_two_agent(brief: Brief, catalogue: list[Maker]) -> tuple[list[Candidate], Assessment, int]:
    """Full Role B discover + Role C assess + bounded 1-retry revision + split recheck."""
    revisions = 0
    disc = discover(brief, catalogue, None)
    if not disc.candidates:
        constraint_excluded = any("excluded (" in q for q in disc.questions)
        return [], Assessment(
            status="infeasible" if constraint_excluded else "needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=disc.questions or ["Clarification needed."],
            gaps=[] if constraint_excluded else disc.questions,
        ), revisions

    assessment = _apply_uncovered_exclusions(assess(brief, disc.candidates, catalogue), disc.questions)
    if assessment.status == "infeasible" and assessment.reasons:
        revisions = 1
        revised = discover(brief, catalogue, "; ".join(assessment.reasons))
        if revised.candidates:
            disc = revised
            assessment = _apply_uncovered_exclusions(
                assess(brief, disc.candidates, catalogue), disc.questions
            )

    if assessment.plan_type == "split" and assessment.assignments:
        recheck = recheck_split(brief, assessment.assignments, catalogue, disc.candidates)
        if not recheck.approved and assessment.status == "feasible":
            assessment = assessment.model_copy(
                update={
                    "status": "needs_confirmation" if recheck.combined_cost_lkr is None else "infeasible",
                    "reasons": [*assessment.reasons, *recheck.reasons],
                }
            )
    return disc.candidates[:3], assessment, revisions


def run_comparison(
    cases: list[FeasibilityCase],
    model_mode: str = "fixture",
) -> ComparisonReport:
    """Run all three approaches across identical cases and compute benchmark metrics."""
    runners = {
        "rule_baseline": run_rule_baseline,
        "single_agent": _run_single_agent,
        "two_agent": _run_two_agent,
    }
    expected_feasible_total = sum(1 for c in cases if c.expected_status == "feasible")
    metrics: list[ApproachMetrics] = []
    details: dict[str, list[CaseOutcome]] = {}

    for name, fn in runners.items():
        t0 = time.perf_counter()
        outcomes: list[CaseOutcome] = []
        correct_status = 0
        qualified_top3_hits = 0
        feasible_solved = 0
        feasible_costs: list[int] = []
        exposed_makers: set[str] = set()
        contradictions = 0
        revisions_total = 0
        needs_conf = 0

        for case in cases:
            cands, assessment, revs = fn(case.brief, case.catalogue)
            revisions_total += revs
            if assessment.status == case.expected_status:
                correct_status += 1
            if cands:
                qualified_top3_hits += 1
                exposed_makers.update(c.maker_id for c in cands)
            if assessment.status == "feasible" and case.expected_status == "feasible":
                feasible_solved += 1
                if assessment.indicative_total_lkr is not None:
                    feasible_costs.append(assessment.indicative_total_lkr)
            if assessment.status == "infeasible":
                contradictions += 1
            if assessment.status == "needs_confirmation":
                needs_conf += 1

            outcomes.append(
                CaseOutcome(
                    case_id=case.case_id,
                    expected_status=case.expected_status,
                    actual_status=assessment.status,
                    actual_plan_type=assessment.plan_type,
                    indicative_total_lkr=assessment.indicative_total_lkr,
                    assigned_makers=[a.maker_id for a in assessment.assignments],
                )
            )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        n = max(1, len(cases))
        metrics.append(
            ApproachMetrics(
                approach=name,  # type: ignore[arg-type]
                total_cases=len(cases),
                correct_status_count=correct_status,
                qualified_match_rate=round(qualified_top3_hits / n, 3),
                feasible_fulfilment_rate=round(feasible_solved / max(1, expected_feasible_total), 3),
                avg_indicative_cost_lkr=(
                    round(sum(feasible_costs) / len(feasible_costs), 2)
                    if feasible_costs
                    else None
                ),
                fair_exposure_unique_makers=len(exposed_makers),
                contradictions_caught=contradictions,
                revisions_triggered=revisions_total,
                needs_confirmation_count=needs_conf,
                latency_ms=elapsed_ms,
                model_mode=model_mode,
            )
        )
        details[name] = outcomes

    return ComparisonReport(metrics=metrics, details=details)
