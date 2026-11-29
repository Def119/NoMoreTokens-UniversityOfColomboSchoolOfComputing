"""Evaluation runners for 3-way (legacy) and 4-way empirical benchmarks."""
from __future__ import annotations

import os
import time
from typing import Literal
from pydantic import BaseModel, Field

from project.api.graph_runner import run_makewise_graph
from project.api.schemas import MakerCapabilities, MakerPublicOut, ShowcaseWorkOut
from project.contracts.models import Assessment, Assignment, Brief, Candidate, Maker
from project.discovery import discover, recheck_split
from project.discovery.catalogue import PILOT_CATALOGUE
from project.evaluation.baseline import run_ner_tfidf_cosine, run_rule_baseline
from project.evaluation.single_prompt_gemini import (
    call_single_prompt_gemini,
    load_replay_cache,
    replay_entry_to_result,
)
from project.feasibility import assess
from project.feasibility.spec import FeasibilityCase


class ApproachMetrics(BaseModel):
    approach: str
    total_cases: int
    correct_status_count: int
    false_feasible_safety_rate: float = 1.0
    qualified_match_rate: float
    feasible_fulfilment_rate: float
    citation_precision: float = 1.0
    exposure_gini: float = 0.0
    revision_recovery_rate: float = 0.0
    avg_indicative_cost_lkr: float | None
    fair_exposure_unique_makers: int
    contradictions_caught: int
    revisions_triggered: int
    needs_confirmation_count: int
    total_tokens: int = 0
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


def _compute_gini(counts: list[int]) -> float:
    n = len(counts)
    total = sum(counts)
    if n == 0 or total == 0:
        return 0.0
    diff_sum = sum(abs(a - b) for a in counts for b in counts)
    return round(diff_sum / (2 * n * total), 3)


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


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
    """Role B discover + Role C assess + bounded 1-retry revision + split recheck."""
    revisions = 0
    disc = discover(brief, catalogue, None)
    if not disc.candidates:
        constraint_excluded = bool(disc.decomposed_skills or disc.exclusions or any("excluded (" in q for q in disc.questions))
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


def _case_to_public_makers(case: FeasibilityCase) -> list[MakerPublicOut]:
    pilot_by_id = {e.maker_id: e for e in PILOT_CATALOGUE}
    public_rows: list[MakerPublicOut] = []
    for m in case.catalogue:
        pilot = pilot_by_id.get(m.maker_id)
        works = [
            ShowcaseWorkOut(
                id=w.id,
                maker_id=m.maker_id,
                kind=case.work_kinds.get(w.id, w.kind),
                title=w.title,
                description=w.description,
            )
            for w in pilot.works
        ] if pilot is not None else [
            ShowcaseWorkOut(
                id=m.evidence_id,
                maker_id=m.maker_id,
                kind=case.work_kinds.get(m.evidence_id, "Project"),
                title=m.sample,
                description=m.sample,
            )
        ]
        maker_tags = [t for t in case.indexed_tags if t.maker_id == m.maker_id]
        maker_offs = [o for o in case.offerings if o.maker_id == m.maker_id]
        public_rows.append(
            MakerPublicOut(
                id=m.maker_id,
                display_name=pilot.display_name if pilot else m.maker_id,
                craft=pilot.craft if pilot else m.skill,
                locality=pilot.locality if pilot else "Colombo",
                services=pilot.bio if pilot else m.sample,
                bio=pilot.bio if pilot else m.sample,
                capabilities=MakerCapabilities(
                    skill=m.skill,
                    material=m.material,
                    unit=m.unit,
                    available_units=m.available_units,
                    lead_days=m.lead_days,
                    unit_price_lkr=m.unit_price_lkr,
                ),
                works=works,
                offerings=maker_offs,
                indexed_tags=maker_tags,
            )
        )
    return public_rows


def _run_langgraph_case(case: FeasibilityCase) -> tuple[list[Candidate], Assessment, int, int, bool]:
    """Run compiled 3-agent LangGraph graph on one evaluation case."""
    public_makers = _case_to_public_makers(case)
    run_res, _ = run_makewise_graph(case.brief, public_makers, mode="fixture")
    revs = sum(1 for msg in run_res.agent_messages if msg.get("action") == "bounded_revision")
    recovered = bool(revs > 0 and run_res.assessment is not None and run_res.assessment.status == "feasible")
    assessment = run_res.assessment or Assessment(
        status="needs_confirmation",
        plan_type=None,
        assignments=[],
        indicative_total_lkr=None,
        reasons=run_res.questions or ["Clarification requested."],
        gaps=run_res.questions,
    )
    tokens = _estimate_tokens(case.brief.idea) * (1 + revs)
    return run_res.candidates[:3], assessment, revs, tokens, recovered


def _valid_work_ids_for_case(case: FeasibilityCase) -> dict[str, set[str]]:
    pilot_by_id = {e.maker_id: e for e in PILOT_CATALOGUE}
    valid: dict[str, set[str]] = {}
    for m in case.catalogue:
        ids = {m.evidence_id, m.maker_id}
        if m.maker_id in pilot_by_id:
            ids.update(w.id for w in pilot_by_id[m.maker_id].works)
        for t in case.indexed_tags:
            if t.maker_id == m.maker_id:
                ids.add(t.item_id)
        valid[m.maker_id] = ids
    return valid


def _evaluate_approach(
    name: str,
    cases: list[FeasibilityCase],
    executor,
    model_mode: str,
) -> tuple[ApproachMetrics, list[CaseOutcome]]:
    t0 = time.perf_counter()
    outcomes: list[CaseOutcome] = []
    correct_status = 0
    qualified_top3_hits = 0
    feasible_solved = 0
    feasible_costs: list[int] = []
    exposed_counts: dict[str, int] = {
        m.maker_id: 0 for c in cases for m in c.catalogue
    }
    contradictions = 0
    revisions_total = 0
    revisions_recovered = 0
    needs_conf = 0
    non_feasible_total = 0
    false_feasible = 0
    total_citations = 0
    valid_citations = 0
    total_tokens = 0
    expected_feasible_total = sum(1 for c in cases if c.expected_status == "feasible")

    for case in cases:
        cands, assessment, revs, tokens, recovered = executor(case)
        revisions_total += revs
        if recovered:
            revisions_recovered += 1
        total_tokens += tokens

        valid_map = _valid_work_ids_for_case(case)
        for cand in cands:
            allowed = valid_map.get(cand.maker_id, set())
            for eid in cand.evidence_ids:
                total_citations += 1
                if eid in allowed:
                    valid_citations += 1
            if cand.maker_id in exposed_counts:
                exposed_counts[cand.maker_id] += 1

        if case.expected_status != "feasible":
            non_feasible_total += 1
            if assessment.status == "feasible":
                false_feasible += 1

        if assessment.status == case.expected_status:
            correct_status += 1
        if cands:
            qualified_top3_hits += 1
        if assessment.status == "feasible" and case.expected_status == "feasible":
            if case.expected_assignments:
                expected_top = {a.maker_id for a in case.expected_assignments}
                actual_assigned = {a.maker_id for a in assessment.assignments}
                actual_cands = {c.maker_id for c in cands}
                if (expected_top & actual_assigned) or (expected_top & actual_cands):
                    feasible_solved += 1
            else:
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
    safety_rate = round(1.0 - (false_feasible / max(1, non_feasible_total)), 3)
    cit_prec = round(valid_citations / max(1, total_citations), 3) if total_citations else 1.0
    gini = _compute_gini(list(exposed_counts.values()))
    rev_recovery = round(revisions_recovered / max(1, revisions_total), 3) if revisions_total else 0.0
    unique_exposed = sum(1 for v in exposed_counts.values() if v > 0)

    return (
        ApproachMetrics(
            approach=name,
            total_cases=len(cases),
            correct_status_count=correct_status,
            false_feasible_safety_rate=safety_rate,
            qualified_match_rate=round(qualified_top3_hits / n, 3),
            feasible_fulfilment_rate=round(feasible_solved / max(1, expected_feasible_total), 3),
            citation_precision=cit_prec,
            exposure_gini=gini,
            revision_recovery_rate=rev_recovery,
            avg_indicative_cost_lkr=(
                round(sum(feasible_costs) / len(feasible_costs), 2)
                if feasible_costs
                else None
            ),
            fair_exposure_unique_makers=unique_exposed,
            contradictions_caught=contradictions,
            revisions_triggered=revisions_total,
            needs_confirmation_count=needs_conf,
            total_tokens=total_tokens,
            latency_ms=elapsed_ms,
            model_mode=model_mode,
        ),
        outcomes,
    )


def run_comparison(
    cases: list[FeasibilityCase],
    model_mode: str = "fixture",
) -> ComparisonReport:
    """Run legacy 3-way comparison across cases (used by existing spec tests)."""
    runners = {
        "rule_baseline": lambda c: (*run_rule_baseline(c.brief, c.catalogue), 0, False),
        "single_agent": lambda c: (*_run_single_agent(c.brief, c.catalogue), _estimate_tokens(c.brief.idea), False),
        "two_agent": _run_langgraph_case,
    }
    metrics: list[ApproachMetrics] = []
    details: dict[str, list[CaseOutcome]] = {}
    for name, fn in runners.items():
        m, outs = _evaluate_approach(name, cases, fn, model_mode)
        metrics.append(m)
        details[name] = outs
    return ComparisonReport(metrics=metrics, details=details)


def run_four_way_evaluation(
    cases: list[FeasibilityCase],
    *,
    use_replay: bool = True,
    model_mode: str = "fixture",
) -> ComparisonReport:
    """Run honest 4-way benchmark across all approaches on identical cases."""
    replay_cache = load_replay_cache() if use_replay else {}

    def _single_prompt_exec(case: FeasibilityCase) -> tuple[list[Candidate], Assessment, int, int, bool]:
        entry = replay_cache.get(case.case_id)
        if entry is None:
            if os.getenv("GEMINI_API_KEY", "").strip() and not use_replay:
                entry = call_single_prompt_gemini(
                    case.case_id, case.brief, case.catalogue, offerings=case.offerings
                )
            else:
                return (*_run_single_agent(case.brief, case.catalogue), _estimate_tokens(str(case.model_dump())), False)
        cands, assessment, revs, tokens = replay_entry_to_result(entry, case.catalogue)
        return cands, assessment, revs, tokens, False

    runners = {
        "rule_baseline": lambda c: (*run_rule_baseline(c.brief, c.catalogue), 0, False),
        "ner_tfidf_cosine": lambda c: (*run_ner_tfidf_cosine(c.brief, c.catalogue), 0, False),
        "single_prompt_gemini": _single_prompt_exec,
        "langgraph_3_agent": _run_langgraph_case,
    }
    metrics: list[ApproachMetrics] = []
    details: dict[str, list[CaseOutcome]] = {}
    for name, fn in runners.items():
        mode_tag = "gemini-flash-lite-latest" if (name == "single_prompt_gemini" and replay_cache) else model_mode
        m, outs = _evaluate_approach(name, cases, fn, mode_tag)
        metrics.append(m)
        details[name] = outs
    return ComparisonReport(metrics=metrics, details=details)


def format_markdown_report(report: ComparisonReport) -> str:
    header = (
        "| Approach | Status Acc | False-Feasible Safety | Top-3 Match | Feasible Fulfilment | "
        "Citation Prec | Exposure Gini | Rev Recovery | Tokens | Latency (ms) |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    )
    rows = [
        (
            f"| `{m.approach}` | {m.correct_status_count}/{m.total_cases} | "
            f"{m.false_feasible_safety_rate:.3f} | {m.qualified_match_rate:.3f} | "
            f"{m.feasible_fulfilment_rate:.3f} | {m.citation_precision:.3f} | "
            f"{m.exposure_gini:.3f} | {m.revision_recovery_rate:.3f} | "
            f"{m.total_tokens} | {m.latency_ms:.1f} |"
        )
        for m in report.metrics
    ]
    return "\n".join([header, *rows])


if __name__ == "__main__":
    from project.evaluation.frozen_snapshot import load_frozen_snapshot

    snap = load_frozen_snapshot()
    rep = run_four_way_evaluation(snap.cases, use_replay=True, model_mode="fixture")
    print(format_markdown_report(rep))
