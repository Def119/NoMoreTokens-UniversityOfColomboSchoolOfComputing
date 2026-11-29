"""Orchestrator bridging Role A's API to Role B (discover) and Role C (assess)."""
import importlib
import inspect
from typing import cast

from project.api.schemas import MakerPublicOut, RequestRunResult
from project.contracts.models import (
    Assess,
    Assessment,
    Assignment,
    Brief,
    Candidate,
    Discover,
    DiscoveryResult,
    Maker,
)
from project.discovery.skills import interpret


def to_contract_catalogue(makers: list[MakerPublicOut]) -> list[Maker]:
    """Map public catalogue records into the shared contract Maker model."""
    rows: list[Maker] = []
    for m in makers:
        cap = m.capabilities
        primary_work = m.works[0] if m.works else None
        rows.append(
            Maker(
                maker_id=m.id,
                skill=cap.skill or m.craft,
                material=cap.material,
                evidence_id=primary_work.id if primary_work else m.id,
                sample=primary_work.title if primary_work else m.display_name,
                available_units=cap.available_units,
                unit=cap.unit or "piece",
                lead_days=cap.lead_days,
                unit_price_lkr=cap.unit_price_lkr,
            )
        )
    return rows


def _load_discover() -> Discover | None:
    try:
        mod = importlib.import_module("project.discovery")
        fn = getattr(mod, "discover", None)
        return cast(Discover, fn) if callable(fn) else None
    except ImportError:
        return None


def _load_assess() -> Assess | None:
    try:
        mod = importlib.import_module("project.feasibility")
        fn = getattr(mod, "assess", None)
        return cast(Assess, fn) if callable(fn) else None
    except ImportError:
        return None


def _load_split_recheck():
    try:
        mod = importlib.import_module("project.discovery")
        fn = getattr(mod, "recheck_split", None)
        return fn if callable(fn) else None
    except ImportError:
        return None


def _material_matches(brief_material: str | None, maker_material: str | None) -> bool:
    if not brief_material or not maker_material:
        return True
    b = brief_material.strip().casefold()
    m = maker_material.strip().casefold()
    return b in m or m in b


def _fallback_discover(
    brief: Brief,
    catalogue_public: list[MakerPublicOut],
    feedback: str | None = None,
) -> DiscoveryResult:
    """Contract-compatible discovery fallback using existing skills.interpret + showcase IDs."""
    sources: list[str] = []
    owners: list[tuple[str, str | None, str]] = []
    for maker in catalogue_public:
        sources.append(f"{maker.craft}. {maker.services} {maker.bio}")
        owners.append((maker.id, None, maker.display_name))
        for work in maker.works:
            sources.append(f"{work.title}. {work.description}")
            owners.append((maker.id, work.id, work.title))

    query_parts = [brief.idea]
    if brief.material:
        query_parts.append(brief.material)
    if brief.unit:
        query_parts.append(brief.unit)
    interp = interpret(" ".join(query_parts), sources)
    questions: list[str] = []
    if interp.question:
        questions.append(interp.question)
    if not interp.tasks:
        return DiscoveryResult(
            questions=questions or ["What materials, dimensions, budget or timeline do you have in mind?"],
            candidates=[],
        )

    if len(interp.tasks) >= 2 and brief.budget_lkr is None and brief.deadline_days is None and brief.quantity is None:
        questions.append("Could you share approximate dimensions, target budget (LKR), or preferred timeline?")

    by_maker: dict[str, dict] = {}
    maker_lookup = {m.id: m for m in catalogue_public}
    for task in interp.tasks:
        for tag in interp.tags:
            if tag.skill.casefold() != task.skill.casefold() or not 0 <= tag.source < len(sources):
                continue
            maker_id, work_id, title = owners[tag.source]
            maker_obj = maker_lookup[maker_id]
            if not _material_matches(brief.material, maker_obj.capabilities.material):
                continue
            entry = by_maker.setdefault(
                maker_id,
                {"evidence_ids": [], "reasons": [], "tasks": set()},
            )
            if work_id and work_id not in entry["evidence_ids"]:
                entry["evidence_ids"].append(work_id)
            elif not work_id and maker_id not in entry["evidence_ids"]:
                entry["evidence_ids"].append(maker_id)
            entry["tasks"].add(task.skill)
            reason_piece = f"{task.skill}: {title}"
            if reason_piece not in entry["reasons"]:
                entry["reasons"].append(reason_piece)

    candidates: list[Candidate] = []
    for maker_id, info in by_maker.items():
        if feedback and "shortfall" in feedback.lower():
            # Include all matching candidates on revision pass.
            pass
        m = maker_lookup[maker_id]
        missing: list[str] = []
        if m.capabilities.available_units is None:
            missing.append("available capacity")
        if m.capabilities.unit_price_lkr is None:
            missing.append("indicative unit price")
        if m.capabilities.lead_days is None:
            missing.append("lead time")
        candidates.append(
            Candidate(
                maker_id=maker_id,
                evidence_ids=info["evidence_ids"],
                reason="; ".join(info["reasons"]),
                missing=missing,
            )
        )

    return DiscoveryResult(questions=questions, candidates=candidates)


def _fallback_assess(
    brief: Brief,
    candidates: list[Candidate],
    catalogue: list[Maker],
) -> Assessment:
    """Deterministic feasibility fallback enforcing capacity, deadline, budget, and unknown rules."""
    if not candidates:
        return Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["No verified catalogue evidence matched every part of this brief yet."],
            gaps=["Clarify required craft, materials, or browse workshops directly."],
        )

    by_id = {m.maker_id: m for m in catalogue}
    selected = [by_id[c.maker_id] for c in candidates if c.maker_id in by_id]
    distinct_skills = {m.skill.casefold() for m in selected}

    # Complementary multi-craft collaboration (e.g., Woodwork + Painting for cafe wall).
    if len(distinct_skills) >= 2 and (brief.quantity is None or brief.quantity <= 1):
        # Pick at most one workshop per requested task/skill (preferring matching primary skill & lower price).
        best_by_task: dict[str, tuple[tuple[int, int], Candidate, Maker]] = {}
        for cand in candidates:
            m = by_id.get(cand.maker_id)
            if not m:
                continue
            task_names = [
                part.split(":", 1)[0].strip()
                for part in cand.reason.split(";")
                if ":" in part
            ] or [m.skill]
            for task_name in task_names:
                task_key = task_name.casefold()
                primary_mismatch = (
                    0
                    if m.skill.casefold() in task_key or task_key in m.skill.casefold()
                    else 1
                )
                price_rank = m.unit_price_lkr if m.unit_price_lkr is not None else 10**9
                score = (primary_mismatch, price_rank)
                existing = best_by_task.get(task_key)
                if existing is None or score < existing[0]:
                    best_by_task[task_key] = (score, cand, m)

        chosen_pairs: list[tuple[Candidate, Maker]] = []
        seen_makers: set[str] = set()
        for _, cand, m in best_by_task.values():
            if m.maker_id not in seen_makers:
                seen_makers.add(m.maker_id)
                chosen_pairs.append((cand, m))

        gaps: list[str] = []
        total = 0
        has_all_prices = True
        assignments: list[Assignment] = []
        for cand, m in chosen_pairs:
            assignments.append(Assignment(maker_id=m.maker_id, quantity=1, task=cand.reason))
            if m.unit_price_lkr is None:
                has_all_prices = False
                gaps.append(f"{m.maker_id}: indicative price requires workshop confirmation.")
            else:
                total += m.unit_price_lkr
            if m.lead_days is None:
                gaps.append(f"{m.maker_id}: lead time requires confirmation.")
            elif brief.deadline_days is not None and m.lead_days > brief.deadline_days:
                return Assessment(
                    status="infeasible",
                    plan_type="collaboration",
                    assignments=assignments,
                    indicative_total_lkr=total if has_all_prices else None,
                    reasons=[f"{m.maker_id} needs {m.lead_days} days, exceeding the {brief.deadline_days}-day deadline."],
                    gaps=gaps,
                )
        if brief.budget_lkr is None:
            gaps.append("Confirm target budget and dimensions with the workshops.")
        elif has_all_prices and total > brief.budget_lkr:
            return Assessment(
                status="infeasible",
                plan_type="collaboration",
                assignments=assignments,
                indicative_total_lkr=total,
                reasons=[f"Indicative collaboration total LKR {total:,} exceeds budget LKR {brief.budget_lkr:,}."],
                gaps=gaps,
            )
        if brief.deadline_days is None:
            gaps.append("Confirm target completion deadline.")
        status = "feasible" if has_all_prices and not gaps else "needs_confirmation"
        return Assessment(
            status=status,
            plan_type="collaboration",
            assignments=assignments,
            indicative_total_lkr=total if has_all_prices else None,
            reasons=["Complementary skills identified across candidate workshops."],
            gaps=gaps,
        )

    qty = brief.quantity or 1
    eligible: list[Maker] = []
    gaps: list[str] = []
    incompatible_materials = False
    for m in selected:
        if not _material_matches(brief.material, m.material):
            incompatible_materials = True
            continue
        if brief.unit and m.unit and brief.unit.strip().casefold() != m.unit.strip().casefold():
            gaps.append(f"{m.maker_id}: capacity unit is '{m.unit}' rather than '{brief.unit}'.")
            continue
        if m.lead_days is None or m.available_units is None or m.unit_price_lkr is None:
            gaps.append(f"{m.maker_id}: capacity, lead time, or price needs confirmation.")
            continue
        if brief.deadline_days is not None and m.lead_days > brief.deadline_days:
            gaps.append(f"{m.maker_id}: lead time is {m.lead_days} days (exceeds {brief.deadline_days}-day deadline).")
            continue
        eligible.append(m)

    if not eligible:
        if incompatible_materials:
            return Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=[f"No candidate workshop matches requested material '{brief.material}'."],
                gaps=gaps,
            )
        if any(
            m.lead_days is not None and brief.deadline_days is not None and m.lead_days > brief.deadline_days
            for m in selected
        ):
            return Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=[f"No candidate workshop can deliver within {brief.deadline_days} days."],
                gaps=gaps,
            )
        return Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[Assignment(maker_id=m.maker_id, quantity=None) for m in selected[:2]],
            indicative_total_lkr=None,
            reasons=["Critical capacity or pricing fields are missing."],
            gaps=gaps or ["Confirm workshop capacity, pricing, and lead time."],
        )

    eligible.sort(key=lambda m: (m.unit_price_lkr or 0, -(m.available_units or 0)))
    primary = eligible[0]
    if (primary.available_units or 0) >= qty:
        total = qty * (primary.unit_price_lkr or 0)
        if brief.budget_lkr is not None and total > brief.budget_lkr:
            return Assessment(
                status="infeasible",
                plan_type="single",
                assignments=[Assignment(maker_id=primary.maker_id, quantity=qty)],
                indicative_total_lkr=total,
                reasons=[f"Indicative total LKR {total:,} exceeds budget LKR {brief.budget_lkr:,}."],
                gaps=[],
            )
        return Assessment(
            status="feasible",
            plan_type="single",
            assignments=[Assignment(maker_id=primary.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=[f"{primary.maker_id} can fulfil {qty} units within capacity and deadline."],
            gaps=[],
        )

    if brief.divisible and len(eligible) >= 2:
        best_split: tuple[int, Maker, int, Maker, int] | None = None
        over_budget_split: tuple[int, Maker, int, Maker, int] | None = None
        for i in range(len(eligible)):
            for j in range(i + 1, len(eligible)):
                first = eligible[i]
                second = eligible[j]
                if first.skill.casefold() != second.skill.casefold():
                    continue
                q1 = min(qty, first.available_units or 0)
                rem = qty - q1
                q2 = min(rem, second.available_units or 0)
                if q1 + q2 != qty or q1 <= 0 or q2 <= 0:
                    continue
                total = q1 * (first.unit_price_lkr or 0) + q2 * (second.unit_price_lkr or 0)
                candidate_split = (total, first, q1, second, q2)
                if brief.budget_lkr is not None and total > brief.budget_lkr:
                    if over_budget_split is None or total < over_budget_split[0]:
                        over_budget_split = candidate_split
                elif best_split is None or total < best_split[0]:
                    best_split = candidate_split

        if best_split is not None:
            total, first, q1, second, q2 = best_split
            return Assessment(
                status="feasible",
                plan_type="split",
                assignments=[
                    Assignment(maker_id=first.maker_id, quantity=q1),
                    Assignment(maker_id=second.maker_id, quantity=q2),
                ],
                indicative_total_lkr=total,
                reasons=[f"Compatible split across {first.maker_id} ({q1}) and {second.maker_id} ({q2})."],
                gaps=[],
            )
        if over_budget_split is not None:
            total, first, q1, second, q2 = over_budget_split
            return Assessment(
                status="infeasible",
                plan_type="split",
                assignments=[
                    Assignment(maker_id=first.maker_id, quantity=q1),
                    Assignment(maker_id=second.maker_id, quantity=q2),
                ],
                indicative_total_lkr=total,
                reasons=[f"Combined split total LKR {total:,} exceeds budget LKR {brief.budget_lkr:,}."],
                gaps=[],
            )

    return Assessment(
        status="infeasible",
        plan_type=None,
        assignments=[],
        indicative_total_lkr=None,
        reasons=[f"Requested quantity {qty} exceeds available workshop capacity."],
        gaps=gaps,
    )


def _sanitize_candidates(
    candidates: list[Candidate],
    catalogue_public: list[MakerPublicOut],
    trace: list[str],
) -> list[Candidate]:
    """Keep only verified maker and portfolio work IDs from the current catalogue."""
    valid_works_by_maker = {
        m.id: {m.id, *(w.id for w in m.works)} for m in catalogue_public
    }
    cleaned: list[Candidate] = []
    for cand in candidates:
        allowed = valid_works_by_maker.get(cand.maker_id)
        if allowed is None:
            trace.append(f"Dropped unknown maker candidate '{cand.maker_id}'.")
            continue
        verified_ids = [eid for eid in cand.evidence_ids if eid in allowed]
        if len(verified_ids) != len(cand.evidence_ids):
            trace.append(f"Filtered unverified evidence IDs for '{cand.maker_id}'.")
        cleaned.append(cand.model_copy(update={"evidence_ids": verified_ids}))
    return cleaned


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


def run_request_pipeline(
    brief: Brief,
    catalogue_public: list[MakerPublicOut],
    mode: str = "fixture",
    exposure_counts: dict[str, int] | None = None,
) -> tuple[RequestRunResult, list[str]]:
    """Run Discovery -> Feasibility with at most one bounded revision retry."""
    trace: list[str] = []
    contract_catalogue = to_contract_catalogue(catalogue_public)
    indexed_tags = [tag for m in catalogue_public for tag in m.indexed_tags]
    all_offerings = [off for m in catalogue_public for off in m.offerings]
    work_kinds = {w.id: w.kind for m in catalogue_public for w in m.works}
    discover_fn = _load_discover()
    assess_fn = _load_assess()

    def _call_discover(feedback_msg: str | None) -> DiscoveryResult:
        if discover_fn is None:
            return _fallback_discover(brief, catalogue_public, feedback_msg)
        params = inspect.signature(discover_fn).parameters
        kwargs: dict = {}
        if "indexed_tags" in params and indexed_tags:
            kwargs["indexed_tags"] = indexed_tags
        if "work_kinds" in params and work_kinds:
            kwargs["work_kinds"] = work_kinds
        if "exposure_counts" in params and exposure_counts is not None:
            kwargs["exposure_counts"] = exposure_counts
        return discover_fn(brief, contract_catalogue, feedback_msg, **kwargs)  # type: ignore[call-arg]

    def _call_assess(cands: list[Candidate], disc: DiscoveryResult) -> Assessment:
        if assess_fn is None:
            return _fallback_assess(brief, cands, contract_catalogue)
        params = inspect.signature(assess_fn).parameters
        kwargs: dict = {}
        if "offerings" in params and all_offerings:
            kwargs["offerings"] = all_offerings
        if "pathways" in params and disc.pathways:
            kwargs["pathways"] = disc.pathways
        return assess_fn(brief, cands, contract_catalogue, **kwargs)  # type: ignore[call-arg]

    discovery = _call_discover(None)
    if discover_fn is not None:
        trace.append("Discovery evaluated the brief using indexed portfolio tags.")
    else:
        trace.append("Discovery evaluated the brief using skills interpretation and showcase evidence.")

    verified_candidates = _sanitize_candidates(discovery.candidates, catalogue_public, trace)
    if not verified_candidates:
        constraint_rejected = any("excluded (" in q for q in discovery.questions)
        if constraint_rejected:
            trace.append("All skill-matched workshops were excluded by mandatory constraints.")
            assessment = Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=[q for q in discovery.questions if "excluded (" in q],
                gaps=[],
            )
            return (
                RequestRunResult(
                    questions=[],
                    candidates=[],
                    assessment=assessment,
                    mode=mode,
                    pathways=discovery.pathways,
                    decomposed_skills=discovery.decomposed_skills,
                    uncovered_tasks=discovery.uncovered_tasks,
                    exclusions=discovery.exclusions,
                ),
                trace,
            )
        trace.append("Discovery requested clarifying details before proposing candidates.")
        return (
            RequestRunResult(
                questions=discovery.questions,
                candidates=[],
                assessment=None,
                mode=mode,
                pathways=discovery.pathways,
                decomposed_skills=discovery.decomposed_skills,
                uncovered_tasks=discovery.uncovered_tasks,
                exclusions=discovery.exclusions,
            ),
            trace,
        )

    assessment = _call_assess(verified_candidates, discovery)
    assessment = _apply_uncovered_exclusions(assessment, discovery.questions)
    trace.append(f"Feasibility returned status={assessment.status} ({assessment.plan_type or 'unassigned'}).")

    # Bounded single retry if feasibility rejects or finds a shortfall.
    if assessment.status == "infeasible" and assessment.reasons:
        feedback = "; ".join(assessment.reasons)
        trace.append(f"Bounded revision requested from discovery: {feedback}")
        revised = _call_discover(feedback)
        revised_candidates = _sanitize_candidates(revised.candidates, catalogue_public, trace)
        if revised_candidates:
            discovery = revised
            verified_candidates = revised_candidates
            assessment = _call_assess(verified_candidates, discovery)
            assessment = _apply_uncovered_exclusions(assessment, discovery.questions)
            trace.append(f"Final feasibility check after revision: status={assessment.status}.")

    recheck_fn = _load_split_recheck()
    if recheck_fn is not None and assessment.plan_type == "split" and assessment.assignments:
        recheck = recheck_fn(brief, assessment.assignments, contract_catalogue, verified_candidates)
        if recheck.approved:
            trace.append(f"Discovery rechecked split quality and cost: {' '.join(recheck.reasons)}")
            if recheck.warnings:
                assessment = assessment.model_copy(update={"gaps": [*assessment.gaps, *recheck.warnings]})
        else:
            trace.append(f"Discovery split recheck flagged issues: {' '.join(recheck.reasons)}")
            if assessment.status == "feasible":
                new_status = "needs_confirmation" if recheck.combined_cost_lkr is None else "infeasible"
                assessment = assessment.model_copy(
                    update={
                        "status": new_status,
                        "reasons": [*assessment.reasons, *recheck.reasons],
                    }
                )

    return (
        RequestRunResult(
            questions=discovery.questions,
            candidates=verified_candidates,
            assessment=assessment,
            mode=mode,
            pathways=discovery.pathways,
            decomposed_skills=discovery.decomposed_skills,
            uncovered_tasks=discovery.uncovered_tasks,
            exclusions=discovery.exclusions,
        ),
        trace,
    )
