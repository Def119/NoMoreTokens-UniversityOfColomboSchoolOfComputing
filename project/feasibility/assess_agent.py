"""Deterministic Production Feasibility Agent for Role C."""
from pydantic import BaseModel

from project.contracts.models import Assessment, Assignment, Brief, Candidate, Maker


class FeasibilityOutcome(BaseModel):
    assessment: Assessment
    revision_reason: str | None = None
    final_status: str


_STAGE_ORDER = {
    "metalwork": 1,
    "metal fabrication": 1,
    "woodwork": 2,
    "woodworking": 2,
    "resin casting": 3,
    "sculpture": 3,
    "sewing": 3,
    "arts and crafts": 4,
    "painting": 5,
}


def _norm(value: str | None) -> str:
    return (value or "").strip().casefold()


def _material_compatible(requested: str | None, offered: str | None) -> bool:
    if not requested or not offered:
        return True
    req = _norm(requested)
    off = _norm(offered)
    return req in off or off in req


def _stage_rank(skill: str) -> int:
    s = _norm(skill)
    for key, rank in _STAGE_ORDER.items():
        if key in s or s in key:
            return rank
    return 9


def _assess_collaboration(
    brief: Brief,
    candidates: list[Candidate],
    by_id: dict[str, Maker],
) -> Assessment:
    """Assess complementary multi-craft plans with availability, sequence, and timing checks."""
    qty = brief.quantity or 1
    best_by_task: dict[str, tuple[tuple[int, int], Candidate, Maker]] = {}
    for cand in candidates:
        maker = by_id.get(cand.maker_id)
        if maker is None:
            continue
        task_names = [
            part.split(":", 1)[0].strip()
            for part in cand.reason.split(";")
            if ":" in part
        ] or [maker.skill]
        for task_name in task_names:
            task_key = _norm(task_name)
            primary_mismatch = (
                0
                if _norm(maker.skill) in task_key or task_key in _norm(maker.skill)
                else 1
            )
            price_rank = maker.unit_price_lkr if maker.unit_price_lkr is not None else 10**9
            score = (primary_mismatch, price_rank)
            existing = best_by_task.get(task_key)
            if existing is None or score < existing[0]:
                best_by_task[task_key] = (score, cand, maker)

    chosen: list[tuple[Candidate, Maker]] = []
    seen_makers: set[str] = set()
    for _, cand, maker in best_by_task.values():
        if maker.maker_id not in seen_makers:
            seen_makers.add(maker.maker_id)
            chosen.append((cand, maker))

    # Order stages by craft production sequence (structural -> casting/craft -> painting/finishing)
    chosen.sort(key=lambda pair: (_stage_rank(pair[1].skill), pair[1].maker_id))

    gaps: list[str] = []
    total = 0
    has_all_prices = True
    has_all_leads = True
    lead_days_list: list[int] = []
    assignments: list[Assignment] = []
    sequence_labels: list[str] = []

    for stage_idx, (cand, maker) in enumerate(chosen, start=1):
        stage_task = f"Stage {stage_idx} ({maker.skill}): {cand.reason}"
        assignments.append(Assignment(maker_id=maker.maker_id, quantity=qty, task=stage_task))
        sequence_labels.append(
            f"{stage_idx}. {maker.maker_id} [{maker.skill}, {maker.lead_days}d]"
            if maker.lead_days is not None
            else f"{stage_idx}. {maker.maker_id} [{maker.skill}, lead time unconfirmed]"
        )

        if maker.available_units is None:
            gaps.append(f"{maker.maker_id}: available capacity requires workshop confirmation.")
        elif maker.available_units < qty:
            return Assessment(
                status="infeasible",
                plan_type="collaboration",
                assignments=assignments,
                indicative_total_lkr=None,
                reasons=[
                    f"{maker.maker_id} has capacity for {maker.available_units} units, below requested {qty}."
                ],
                gaps=gaps,
            )

        if maker.unit_price_lkr is None:
            has_all_prices = False
            gaps.append(f"{maker.maker_id}: indicative price requires workshop confirmation.")
        else:
            total += maker.unit_price_lkr * qty

        if maker.lead_days is None:
            has_all_leads = False
            gaps.append(f"{maker.maker_id}: lead time requires confirmation.")
        else:
            lead_days_list.append(maker.lead_days)
            if brief.deadline_days is not None and maker.lead_days > brief.deadline_days:
                return Assessment(
                    status="infeasible",
                    plan_type="collaboration",
                    assignments=assignments,
                    indicative_total_lkr=total if has_all_prices else None,
                    reasons=[
                        f"{maker.maker_id} needs {maker.lead_days} days, exceeding the {brief.deadline_days}-day deadline."
                    ],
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

    timing_note = ""
    if has_all_leads and lead_days_list:
        parallel_days = max(lead_days_list)
        sequential_days = sum(lead_days_list)
        timing_note = (
            f" Sequence: {' -> '.join(sequence_labels)} "
            f"(parallel prep {parallel_days}d; sequential handoff {sequential_days}d)."
        )

    status = "feasible" if has_all_prices and has_all_leads and not gaps else "needs_confirmation"
    return Assessment(
        status=status,
        plan_type="collaboration",
        assignments=assignments,
        indicative_total_lkr=total if has_all_prices else None,
        reasons=[f"Complementary skills identified across candidate workshops.{timing_note}"],
        gaps=gaps,
    )


def _derive_revision_reason(brief: Brief, assessment: Assessment) -> str | None:
    if assessment.status == "feasible":
        return None
    if assessment.status == "infeasible":
        return "; ".join(assessment.reasons) if assessment.reasons else "Constraints could not be satisfied."
    return "; ".join(assessment.gaps or assessment.reasons)


def assess(
    brief: Brief,
    candidates: list[Candidate],
    catalogue: list[Maker],
) -> Assessment:
    """Deterministically check quantity, units, capacity, lead time, budget, and splits."""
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
    if not selected:
        return Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Candidate makers were not found in the supplied catalogue snapshot."],
            gaps=["Refresh catalogue snapshot before assessing."],
        )

    distinct_skills = {_norm(m.skill) for m in selected}
    if len(distinct_skills) >= 2 and not brief.divisible and (brief.quantity is None or brief.quantity <= 10):
        return _assess_collaboration(brief, candidates, by_id)

    qty = brief.quantity or 1
    eligible: list[Maker] = []
    gaps: list[str] = []
    incompatible_materials = False
    deadline_failed = False

    for maker in selected:
        if not _material_compatible(brief.material, maker.material):
            incompatible_materials = True
            continue
        if brief.unit and maker.unit and _norm(brief.unit) != _norm(maker.unit):
            gaps.append(f"{maker.maker_id}: capacity unit is '{maker.unit}' rather than '{brief.unit}'.")
            continue

        missing_fields: list[str] = []
        if maker.available_units is None:
            missing_fields.append("available capacity")
        if maker.unit_price_lkr is None:
            missing_fields.append("indicative price")
        if maker.lead_days is None:
            missing_fields.append("lead time")
        if missing_fields:
            gaps.append(f"{maker.maker_id}: missing {', '.join(missing_fields)}.")
            continue

        if brief.deadline_days is not None and maker.lead_days > brief.deadline_days:
            deadline_failed = True
            gaps.append(
                f"{maker.maker_id}: lead time is {maker.lead_days} days (exceeds {brief.deadline_days}-day deadline)."
            )
            continue

        eligible.append(maker)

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
        if deadline_failed:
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
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Critical capacity, lead time, or pricing fields are missing."],
            gaps=gaps or ["Confirm workshop capacity, pricing, and lead time."],
        )

    eligible.sort(
        key=lambda m: (
            m.unit_price_lkr or 0,
            -(m.available_units or 0),
            m.lead_days or 0,
            m.maker_id,
        )
    )
    primary = eligible[0]

    # Single-workshop allocation check
    if (primary.available_units or 0) >= qty:
        total = qty * (primary.unit_price_lkr or 0)
        if brief.budget_lkr is not None and total > brief.budget_lkr:
            return Assessment(
                status="infeasible",
                plan_type="single",
                assignments=[Assignment(maker_id=primary.maker_id, quantity=qty)],
                indicative_total_lkr=total,
                reasons=[f"Indicative total LKR {total:,} exceeds budget LKR {brief.budget_lkr:,}."],
                gaps=gaps,
            )
        return Assessment(
            status="feasible",
            plan_type="single",
            assignments=[Assignment(maker_id=primary.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=[f"{primary.maker_id} can fulfil {qty} units within capacity and deadline."],
            gaps=gaps,
        )

    # Divisible split across at most two compatible same-skill workshops
    if brief.divisible and len(eligible) >= 2:
        best_split: tuple[int, Maker, int, Maker, int] | None = None
        over_budget_split: tuple[int, Maker, int, Maker, int] | None = None
        for i in range(len(eligible)):
            for j in range(i + 1, len(eligible)):
                first = eligible[i]
                second = eligible[j]
                if _norm(first.skill) != _norm(second.skill):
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
                gaps=gaps,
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
                gaps=gaps,
            )

    if brief.divisible and any(
        m.available_units is None or m.unit_price_lkr is None or m.lead_days is None
        for m in selected
    ):
        return Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[Assignment(maker_id=primary.maker_id, quantity=primary.available_units)],
            indicative_total_lkr=None,
            reasons=[
                f"{primary.maker_id} covers {primary.available_units} of {qty} units; partner capacity/price requires confirmation."
            ],
            gaps=gaps,
        )

    shortfall = qty - (primary.available_units or 0)
    return Assessment(
        status="infeasible",
        plan_type=None,
        assignments=[],
        indicative_total_lkr=None,
        reasons=[
            f"Requested quantity {qty} exceeds available workshop capacity (shortfall of {shortfall} units)."
        ],
        gaps=gaps,
    )


def assess_with_revision(
    brief: Brief,
    candidates: list[Candidate],
    catalogue: list[Maker],
) -> FeasibilityOutcome:
    """Assess candidates and return an explicit revision reason alongside the final status."""
    result = assess(brief, candidates, catalogue)
    return FeasibilityOutcome(
        assessment=result,
        revision_reason=_derive_revision_reason(brief, result),
        final_status=result.status,
    )
