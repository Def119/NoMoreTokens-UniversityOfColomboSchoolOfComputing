"""Deterministic Production Feasibility Agent (Agent 3) for Role C.

Supports fixed batch capacity, throughput rates (units/day * deadline_days),
and bespoke custom estimated (est) min-max day ranges across multi-pathway plans.
"""
from __future__ import annotations

from datetime import date, timedelta
import math
from pydantic import BaseModel

from project.contracts.models import (
    Assessment,
    Assignment,
    BookingSpec,
    Brief,
    Candidate,
    Maker,
    OfferingSpec,
    PathwaySpec,
    RejectionReason,
)
from project.discovery.pathways import detect_material_substitution, extract_requested_materials


class FeasibilityOutcome(BaseModel):
    assessment: Assessment
    revision_reason: str | None = None
    final_status: str


_STAGE_ORDER = {
    "metalwork": 1,
    "metal fabrication": 1,
    "acrylic fabrication": 2,
    "woodwork": 2,
    "woodworking": 2,
    "resin casting": 3,
    "sculpture": 3,
    "sewing": 3,
    "arts and crafts": 4,
    "painting": 5,
}

_MATERIAL_FAMILIES = (
    {"metal", "steel", "brass", "iron", "aluminum", "copper"},
    {"wood", "timber", "oak", "mahogany", "teak"},
)


def _norm(value: str | None) -> str:
    return (value or "").strip().casefold()


def _material_compatible(requested: str | None, offered: str | None) -> bool:
    if not requested or not offered:
        return True
    req = _norm(requested)
    off = _norm(offered)
    if req in off or off in req:
        return True
    for family in _MATERIAL_FAMILIES:
        broad = "metal" if "metal" in family else "wood"
        if (req == broad and off in family) or (off == broad and req in family):
            return True
    return False


def _stage_rank(skill: str) -> int:
    s = _norm(skill)
    for key, rank in _STAGE_ORDER.items():
        if key in s or s in key:
            return rank
    return 9


class _ResolvedCapability(BaseModel):
    available_units: int | None
    lead_days: int | None
    lead_days_min: int | None
    lead_days_max: int | None
    unit_price_lkr: int | None
    is_estimated: bool = False
    est_note: str | None = None
    daily_rate: int | None = None
    slot_gap: str | None = None


_ACTIVE_BOOKING_STATUSES = {"accepted", "in_progress", "blocked"}


def _compute_booking_overlap(
    bookings: list[BookingSpec],
    offering_id: str | None,
    horizon_days: int | None,
    reference_date: date | None = None,
) -> tuple[int, int]:
    """Count unique occupied calendar days and reserved units overlapping [today, today + horizon - 1]."""
    if not bookings:
        return (0, 0)
    if horizon_days is not None and horizon_days <= 0:
        return (0, 0)

    today = reference_date or date.today()
    span = horizon_days if horizon_days is not None else 30
    window_start = today
    window_end = today + timedelta(days=max(1, span) - 1)

    occupied_days: set[date] = set()
    reserved_units = 0
    for b in bookings:
        if b.status not in _ACTIVE_BOOKING_STATUSES:
            continue
        if b.offering_id is not None and offering_id is not None and b.offering_id != offering_id:
            continue
        if b.end_date < window_start or b.start_date > window_end:
            continue
        overlap_start = max(b.start_date, window_start)
        overlap_end = min(b.end_date, window_end)
        cursor = overlap_start
        while cursor <= overlap_end:
            occupied_days.add(cursor)
            cursor += timedelta(days=1)
        reserved_units += b.reserved_units or 0
    return (len(occupied_days), reserved_units)


def _pick_offering(
    maker: Maker,
    brief: Brief,
    offerings: list[OfferingSpec],
    maker_bookings: list[BookingSpec] | None = None,
    reference_date: date | None = None,
) -> OfferingSpec | None:
    if not offerings:
        return None
    qty = brief.quantity or 1
    scored: list[tuple[tuple[int, int, int, int, int], int, OfferingSpec]] = []
    for idx, off in enumerate(offerings):
        if brief.unit and _norm(off.unit) != _norm(brief.unit):
            continue
        if brief.material and off.material and not _material_compatible(brief.material, off.material):
            continue
        exact_mat = 0 if (brief.material and off.material and _norm(brief.material) == _norm(off.material)) else 1
        horizon = brief.deadline_days if brief.deadline_days is not None else (off.lead_days_max or off.lead_days_min or maker.lead_days or 14)
        overlap_days, overlap_units = _compute_booking_overlap(
            maker_bookings or [],
            off.offering_id,
            horizon,
            reference_date=reference_date,
        )
        # Estimate rough capacity/deadline fit to prefer capable offerings when a maker lists multiple.
        if off.offering_kind == "rate" and off.daily_rate is not None and brief.deadline_days is not None:
            open_days_with_bookings = max(0, brief.deadline_days - (off.booked_days or 0) - overlap_days)
            open_days_manual = max(0, brief.deadline_days - (off.booked_days or 0))
            cap_by_days = max(0, off.daily_rate * open_days_with_bookings - (off.booked_units or 0))
            cap_by_units = max(0, off.daily_rate * open_days_manual - (off.booked_units or 0) - overlap_units)
            est_cap = min(cap_by_days, cap_by_units)
            if off.available_units is not None:
                est_cap = min(max(0, off.available_units - (off.booked_units or 0) - overlap_units), est_cap)
        elif off.available_units is not None:
            est_cap = max(0, off.available_units - (off.booked_units or 0) - overlap_units)
        else:
            est_cap = qty
        cap_miss = 0 if est_cap >= qty else 1
        lead_check = (off.lead_days_min or 0) + (off.booked_days or 0) + overlap_days
        lead_miss = 0 if (brief.deadline_days is None or lead_check <= brief.deadline_days) else 1
        budget_miss = (
            0
            if (brief.budget_lkr is None or off.unit_price_lkr is None or qty * off.unit_price_lkr <= brief.budget_lkr)
            else 1
        )
        kind_rank = 0 if off.offering_kind == "rate" else 1
        scored.append(((exact_mat, cap_miss, lead_miss, budget_miss, kind_rank), idx, off))
    if scored:
        scored.sort(key=lambda item: (item[0], item[1]))
        return scored[0][2]
    return offerings[0]


def _resolve_capability(
    maker: Maker,
    brief: Brief,
    offerings_by_maker: dict[str, list[OfferingSpec]],
    bookings_by_maker: dict[str, list[BookingSpec]] | None = None,
    reference_date: date | None = None,
) -> _ResolvedCapability:
    """Resolve effective batch capacity and lead-time range from rate, custom_est offerings, and active bookings."""
    qty = brief.quantity or 1
    maker_bookings = (bookings_by_maker or {}).get(maker.maker_id, [])
    off = _pick_offering(
        maker,
        brief,
        offerings_by_maker.get(maker.maker_id, []),
        maker_bookings=maker_bookings,
        reference_date=reference_date,
    )
    if off is None:
        horizon = brief.deadline_days if brief.deadline_days is not None else (maker.lead_days or 14)
        overlap_days, overlap_units = _compute_booking_overlap(
            maker_bookings,
            None,
            horizon,
            reference_date=reference_date,
        )
        eff_cap = max(0, maker.available_units - overlap_units) if maker.available_units is not None else None
        eff_lead = (maker.lead_days + overlap_days) if maker.lead_days is not None else None
        return _ResolvedCapability(
            available_units=eff_cap,
            lead_days=eff_lead,
            lead_days_min=eff_lead,
            lead_days_max=eff_lead,
            unit_price_lkr=maker.unit_price_lkr,
            is_estimated=False,
        )

    unit_price = off.unit_price_lkr if off.unit_price_lkr is not None else maker.unit_price_lkr
    booked_days = off.booked_days or 0
    booked_units = off.booked_units or 0

    if off.offering_kind == "rate" and off.daily_rate is not None:
        needed_days = max(1, math.ceil(qty / off.daily_rate))
        horizon = (
            brief.deadline_days
            if brief.deadline_days is not None
            else (off.lead_days_max or off.lead_days_min or maker.lead_days or (needed_days + booked_days))
        )
        overlap_days, overlap_units = _compute_booking_overlap(
            maker_bookings,
            off.offering_id,
            horizon,
            reference_date=reference_date,
        )
        if brief.deadline_days is not None:
            open_days_with_bookings = max(0, brief.deadline_days - booked_days - overlap_days)
            open_days_manual = max(0, brief.deadline_days - booked_days)
            cap_by_days = max(0, off.daily_rate * open_days_with_bookings - booked_units)
            cap_by_units = max(0, off.daily_rate * open_days_manual - booked_units - overlap_units)
            rate_cap = min(cap_by_days, cap_by_units)
            if off.available_units is not None:
                eff_cap = min(max(0, off.available_units - booked_units - overlap_units), rate_cap)
            else:
                eff_cap = rate_cap
        elif off.available_units is not None:
            eff_cap = max(0, off.available_units - booked_units - overlap_units)
        else:
            open_days_with_bookings = max(0, horizon - booked_days - overlap_days)
            open_days_manual = max(0, horizon - booked_days)
            cap_by_days = max(0, off.daily_rate * open_days_with_bookings - booked_units)
            cap_by_units = max(0, off.daily_rate * open_days_manual - booked_units - overlap_units)
            eff_cap = min(cap_by_days, cap_by_units)

        lead_min = off.lead_days_min if off.lead_days_min is not None else 1
        prod_days = max(lead_min, math.ceil(min(qty, eff_cap) / off.daily_rate)) if eff_cap > 0 else lead_min
        actual_days = booked_days + overlap_days + prod_days
        unconfirmed_slots = (not off.capacity_confirmed) and (off.available_units is None)
        slot_gap = (
            f"{maker.maker_id}: open capacity slots on rate offering '{off.title}' require booking confirmation."
            if unconfirmed_slots
            else None
        )
        max_days = max(actual_days, (off.lead_days_max or actual_days) + overlap_days) if unconfirmed_slots else actual_days
        return _ResolvedCapability(
            available_units=eff_cap,
            lead_days=actual_days,
            lead_days_min=actual_days,
            lead_days_max=max_days,
            unit_price_lkr=unit_price,
            is_estimated=unconfirmed_slots,
            est_note=off.est_note,
            daily_rate=off.daily_rate,
            slot_gap=slot_gap,
        )

    # custom_est offering: propagate uncertainty range rather than single exact lead day
    est_horizon = brief.deadline_days if brief.deadline_days is not None else (off.lead_days_max or off.lead_days_min or maker.lead_days or 14)
    overlap_days, overlap_units = _compute_booking_overlap(
        maker_bookings,
        off.offering_id,
        est_horizon,
        reference_date=reference_date,
    )
    raw_est_cap = off.available_units if off.available_units is not None else maker.available_units
    est_cap = max(0, raw_est_cap - booked_units - overlap_units) if raw_est_cap is not None else None
    est_min_raw = off.lead_days_min if off.lead_days_min is not None else maker.lead_days
    est_max_raw = (
        off.lead_days_max
        if off.lead_days_max is not None
        else (est_min_raw if est_min_raw is not None else maker.lead_days)
    )
    est_min = (est_min_raw + booked_days + overlap_days) if est_min_raw is not None else None
    est_max = (est_max_raw + booked_days + overlap_days) if est_max_raw is not None else None
    slot_gap = (
        f"{maker.maker_id}: open capacity slots on '{off.title}' require booking confirmation."
        if (not off.capacity_confirmed) and est_cap is None
        else None
    )
    return _ResolvedCapability(
        available_units=est_cap,
        lead_days=est_max,
        lead_days_min=est_min,
        lead_days_max=est_max,
        unit_price_lkr=unit_price,
        is_estimated=True,
        est_note=off.est_note,
        daily_rate=off.daily_rate,
        slot_gap=slot_gap,
    )


def _assess_collaboration(
    brief: Brief,
    candidates: list[Candidate],
    by_id: dict[str, Maker],
    offerings_by_maker: dict[str, list[OfferingSpec]],
    bookings_by_maker: dict[str, list[BookingSpec]] | None = None,
    reference_date: date | None = None,
) -> Assessment:
    """Assess complementary multi-craft plans with availability, sequence, and timing checks."""
    qty = brief.quantity or 1
    best_by_task: dict[str, tuple[tuple[int, int], Candidate, Maker, _ResolvedCapability]] = {}
    for cand in candidates:
        maker = by_id.get(cand.maker_id)
        if maker is None:
            continue
        cap = _resolve_capability(
            maker,
            brief,
            offerings_by_maker,
            bookings_by_maker=bookings_by_maker,
            reference_date=reference_date,
        )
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
            price_rank = cap.unit_price_lkr if cap.unit_price_lkr is not None else 10**9
            score = (primary_mismatch, price_rank)
            existing = best_by_task.get(task_key)
            if existing is None or score < existing[0]:
                best_by_task[task_key] = (score, cand, maker, cap)

    chosen: list[tuple[Candidate, Maker, _ResolvedCapability]] = []
    seen_makers: set[str] = set()
    for _, cand, maker, cap in best_by_task.values():
        if maker.maker_id not in seen_makers:
            seen_makers.add(maker.maker_id)
            chosen.append((cand, maker, cap))

    chosen.sort(key=lambda item: (_stage_rank(item[1].skill), item[1].maker_id))

    gaps: list[str] = []
    exclusions: list[RejectionReason] = []
    total = 0
    has_all_prices = True
    has_all_leads = True
    any_estimated = False
    est_min_sum = 0
    est_max_sum = 0
    parallel_min_max = 0
    parallel_max_max = 0
    lead_days_list: list[int] = []
    assignments: list[Assignment] = []
    sequence_labels: list[str] = []

    for stage_idx, (cand, maker, cap) in enumerate(chosen, start=1):
        any_estimated = any_estimated or cap.is_estimated
        if cap.slot_gap:
            gaps.append(cap.slot_gap)
        stage_task = f"Stage {stage_idx} ({maker.skill}): {cand.reason}"
        assignments.append(Assignment(maker_id=maker.maker_id, quantity=qty, task=stage_task))

        if cap.is_estimated and cap.lead_days_min is not None and cap.lead_days_max is not None:
            lead_label = f"{cap.lead_days_min}-{cap.lead_days_max}d est"
        elif cap.lead_days is not None:
            lead_label = f"{cap.lead_days}d"
        else:
            lead_label = "lead time unconfirmed"
        sequence_labels.append(f"{stage_idx}. {maker.maker_id} [{maker.skill}, {lead_label}]")

        if cap.available_units is None:
            gaps.append(f"{maker.maker_id}: available capacity requires workshop confirmation.")
            exclusions.append(
                RejectionReason(maker_id=maker.maker_id, code="MISSING_INFO", reason="Missing capacity")
            )
        elif cap.available_units < qty:
            msg = f"{maker.maker_id} has capacity for {cap.available_units} units, below requested {qty}."
            return Assessment(
                status="infeasible",
                plan_type="collaboration",
                assignments=assignments,
                indicative_total_lkr=None,
                reasons=[msg],
                gaps=gaps,
                is_estimated=any_estimated,
                exclusions=[*exclusions, RejectionReason(maker_id=maker.maker_id, code="SHORTFALL", reason=msg)],
            )

        if cap.unit_price_lkr is None:
            has_all_prices = False
            gaps.append(f"{maker.maker_id}: indicative price requires workshop confirmation.")
            exclusions.append(
                RejectionReason(maker_id=maker.maker_id, code="MISSING_INFO", reason="Missing price")
            )
        else:
            total += cap.unit_price_lkr * qty

        if cap.lead_days is None:
            has_all_leads = False
            gaps.append(f"{maker.maker_id}: lead time requires confirmation.")
            exclusions.append(
                RejectionReason(maker_id=maker.maker_id, code="MISSING_INFO", reason="Missing lead time")
            )
        else:
            lead_days_list.append(cap.lead_days)
            min_needed = cap.lead_days_min if cap.lead_days_min is not None else cap.lead_days
            max_needed = cap.lead_days_max if cap.lead_days_max is not None else cap.lead_days
            est_min_sum += min_needed
            est_max_sum += max_needed
            parallel_min_max = max(parallel_min_max, min_needed)
            parallel_max_max = max(parallel_max_max, max_needed)
            if brief.deadline_days is not None:
                if min_needed > brief.deadline_days:
                    msg = f"{maker.maker_id} needs at least {min_needed} days, exceeding the {brief.deadline_days}-day deadline."
                    return Assessment(
                        status="infeasible",
                        plan_type="collaboration",
                        assignments=assignments,
                        indicative_total_lkr=total if has_all_prices else None,
                        reasons=[msg],
                        gaps=gaps,
                        is_estimated=any_estimated,
                        estimated_days_range=(
                            (parallel_min_max, parallel_max_max)
                            if brief.parallel_stages
                            else (est_min_sum, est_max_sum)
                        )
                        if any_estimated
                        else None,
                        exclusions=[*exclusions, RejectionReason(maker_id=maker.maker_id, code="DEADLINE_EXCEEDED", reason=msg)],
                    )
                if max_needed > brief.deadline_days and cap.is_estimated and brief.parallel_stages:
                    gaps.append(
                        f"{maker.maker_id}: estimated window ({min_needed}-{max_needed}d est) may exceed {brief.deadline_days}d deadline."
                    )

    sequential_days = sum(lead_days_list)
    parallel_days = max(lead_days_list) if lead_days_list else 0
    combined_range = (
        ((parallel_min_max, parallel_max_max) if brief.parallel_stages else (est_min_sum, est_max_sum))
        if any_estimated and lead_days_list
        else None
    )

    if brief.deadline_days is not None and lead_days_list and not brief.parallel_stages:
        effective_min_days = est_min_sum if any_estimated else sequential_days
        effective_max_days = est_max_sum if any_estimated else sequential_days
        if effective_min_days > brief.deadline_days:
            min_desc = (
                f"{est_min_sum}-{est_max_sum}d est"
                if any_estimated
                else f"{sequential_days}d"
            )
            msg = (
                f"Sequential handoff requires at least {effective_min_days} days ({min_desc} across "
                f"{len(chosen)} stages), exceeding the {brief.deadline_days}-day deadline."
            )
            return Assessment(
                status="infeasible",
                plan_type="collaboration",
                assignments=assignments,
                indicative_total_lkr=total if has_all_prices else None,
                reasons=[msg],
                gaps=gaps,
                is_estimated=any_estimated,
                estimated_days_range=combined_range,
                exclusions=[*exclusions, RejectionReason(maker_id="collaboration", code="DEADLINE_EXCEEDED", reason=msg)],
            )
        if any_estimated and effective_max_days > brief.deadline_days:
            gaps.append(
                f"Sequential handoff window ({est_min_sum}-{est_max_sum}d est) may exceed the {brief.deadline_days}-day deadline."
            )

    if brief.budget_lkr is None:
        gaps.append("Confirm target budget and dimensions with the workshops.")
    elif has_all_prices and total > brief.budget_lkr:
        msg = f"Indicative collaboration total LKR {total:,} exceeds budget LKR {brief.budget_lkr:,}."
        return Assessment(
            status="infeasible",
            plan_type="collaboration",
            assignments=assignments,
            indicative_total_lkr=total,
            reasons=[msg],
            gaps=gaps,
            is_estimated=any_estimated,
            estimated_days_range=combined_range if has_all_leads else None,
            exclusions=[*exclusions, RejectionReason(maker_id="collaboration", code="OVER_BUDGET", reason=msg)],
        )

    if brief.deadline_days is None:
        gaps.append("Confirm target completion deadline.")

    timing_note = ""
    if has_all_leads and lead_days_list:
        est_tag = " [est range]" if any_estimated else ""
        timing_note = (
            f" Sequence: {' -> '.join(sequence_labels)} "
            f"(parallel prep {parallel_days}d; sequential handoff {sequential_days}d){est_tag}."
        )

    est_range = combined_range if has_all_leads else None
    status = "feasible" if has_all_prices and has_all_leads and not gaps else "needs_confirmation"
    return Assessment(
        status=status,
        plan_type="collaboration",
        assignments=assignments,
        indicative_total_lkr=total if has_all_prices else None,
        reasons=[f"Complementary skills identified across candidate workshops.{timing_note}"],
        gaps=gaps,
        is_estimated=any_estimated,
        estimated_days_range=est_range,
        exclusions=exclusions,
    )


def _derive_revision_reason(brief: Brief, assessment: Assessment) -> str | None:
    if assessment.status == "feasible":
        return None
    if assessment.exclusions:
        codes = ", ".join(dict.fromkeys(e.code for e in assessment.exclusions))
        detail = "; ".join(assessment.reasons or [e.reason for e in assessment.exclusions])
        return f"{codes}: {detail}"
    if assessment.status == "infeasible":
        return "; ".join(assessment.reasons) if assessment.reasons else "Constraints could not be satisfied."
    return "; ".join(assessment.gaps or assessment.reasons)


def _assess_single_pool(
    brief: Brief,
    candidates: list[Candidate],
    catalogue: list[Maker],
    offerings_by_maker: dict[str, list[OfferingSpec]],
    bookings_by_maker: dict[str, list[BookingSpec]] | None = None,
    reference_date: date | None = None,
) -> Assessment:
    """Assess one candidate pool (supporting rate capacity, custom_est ranges, splits, and collaboration)."""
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
        return _assess_collaboration(
            brief,
            candidates,
            by_id,
            offerings_by_maker,
            bookings_by_maker=bookings_by_maker,
            reference_date=reference_date,
        )

    qty = brief.quantity or 1
    eligible: list[tuple[Maker, _ResolvedCapability]] = []
    gaps: list[str] = []
    exclusions: list[RejectionReason] = []
    incompatible_materials = False
    deadline_failed = False

    for maker in selected:
        maker_offs = offerings_by_maker.get(maker.maker_id, [])
        maker_bookings = (bookings_by_maker or {}).get(maker.maker_id, [])
        matching_off = _pick_offering(
            maker,
            brief,
            maker_offs,
            maker_bookings=maker_bookings,
            reference_date=reference_date,
        )
        offered_material = (
            matching_off.material
            if matching_off is not None and matching_off.material and _material_compatible(brief.material, matching_off.material)
            else maker.material
        )
        if not _material_compatible(brief.material, offered_material):
            incompatible_materials = True
            exclusions.append(
                RejectionReason(
                    maker_id=maker.maker_id,
                    code="MATERIAL_MISMATCH",
                    reason=f"Material '{maker.material}' incompatible with '{brief.material}'.",
                )
            )
            continue
        if brief.unit and maker.unit and _norm(brief.unit) != _norm(maker.unit):
            msg = f"{maker.maker_id}: capacity unit is '{maker.unit}' rather than '{brief.unit}'."
            gaps.append(msg)
            exclusions.append(RejectionReason(maker_id=maker.maker_id, code="UNIT_MISMATCH", reason=msg))
            continue

        cap = _resolve_capability(
            maker,
            brief,
            offerings_by_maker,
            bookings_by_maker=bookings_by_maker,
            reference_date=reference_date,
        )
        missing_fields: list[str] = []
        if cap.available_units is None:
            missing_fields.append("available capacity")
        if cap.unit_price_lkr is None:
            missing_fields.append("indicative price")
        if cap.lead_days is None:
            missing_fields.append("lead time")
        if missing_fields:
            msg = f"{maker.maker_id}: missing {', '.join(missing_fields)}."
            gaps.append(msg)
            exclusions.append(RejectionReason(maker_id=maker.maker_id, code="MISSING_INFO", reason=msg))
            continue

        min_lead = cap.lead_days_min if cap.lead_days_min is not None else (cap.lead_days or 0)
        if brief.deadline_days is not None and (cap.lead_days or 0) > brief.deadline_days:
            if cap.is_estimated and min_lead <= brief.deadline_days:
                msg = (
                    f"{maker.maker_id}: estimated lead time ({min_lead}-{cap.lead_days_max}d est) "
                    f"may exceed {brief.deadline_days}-day deadline; confirm schedule."
                )
                gaps.append(msg)
            else:
                deadline_failed = True
                msg = f"{maker.maker_id}: lead time is {cap.lead_days} days (exceeds {brief.deadline_days}-day deadline)."
                gaps.append(msg)
                exclusions.append(RejectionReason(maker_id=maker.maker_id, code="DEADLINE_EXCEEDED", reason=msg))
                continue

        eligible.append((maker, cap))

    if not eligible:
        if incompatible_materials:
            return Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=[f"No candidate workshop matches requested material '{brief.material}'."],
                gaps=gaps,
                exclusions=exclusions,
            )
        if deadline_failed:
            return Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=[f"No candidate workshop can deliver within {brief.deadline_days} days."],
                gaps=gaps,
                exclusions=exclusions,
            )
        return Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Critical capacity, lead time, or pricing fields are missing."],
            gaps=gaps or ["Confirm workshop capacity, pricing, and lead time."],
            exclusions=exclusions,
        )

    eligible.sort(
        key=lambda item: (
            item[1].unit_price_lkr or 0,
            -(item[1].available_units or 0),
            item[1].lead_days or 0,
            item[0].maker_id,
        )
    )

    def _cap_range(cap: _ResolvedCapability) -> tuple[int, int] | None:
        if cap.is_estimated and cap.lead_days_min is not None and cap.lead_days_max is not None:
            return (cap.lead_days_min, cap.lead_days_max)
        return None

    primary, primary_cap = eligible[0]
    primary_range = _cap_range(primary_cap)

    # Search all capable same-skill single workshops (ordered lowest total cost first).
    capable_singles = [(m, c) for m, c in eligible if (c.available_units or 0) >= qty]
    within_budget_singles = [
        (m, c)
        for m, c in capable_singles
        if brief.budget_lkr is None or qty * (c.unit_price_lkr or 0) <= brief.budget_lkr
    ]
    if within_budget_singles:
        feasible_singles = [
            (m, c)
            for m, c in within_budget_singles
            if not c.slot_gap
            and not (
                c.is_estimated
                and brief.deadline_days is not None
                and c.lead_days_max is not None
                and c.lead_days_max > brief.deadline_days
            )
        ]
        chosen_maker, chosen_cap = feasible_singles[0] if feasible_singles else within_budget_singles[0]
        chosen_range = _cap_range(chosen_cap)
        total = qty * (chosen_cap.unit_price_lkr or 0)
        est_suffix = (
            f" ({chosen_cap.lead_days_min}-{chosen_cap.lead_days_max} days est)"
            if chosen_range is not None
            else (
                f" at ~{chosen_cap.daily_rate}/day"
                if chosen_cap.daily_rate is not None
                else ""
            )
        )
        single_gaps = [*gaps, chosen_cap.slot_gap] if chosen_cap.slot_gap else list(gaps)
        needs_confirm = bool(chosen_cap.slot_gap) or (
            chosen_cap.is_estimated
            and brief.deadline_days is not None
            and chosen_cap.lead_days_max is not None
            and chosen_cap.lead_days_max > brief.deadline_days
        )
        single_status = "needs_confirmation" if needs_confirm else "feasible"
        return Assessment(
            status=single_status,
            plan_type="single",
            assignments=[Assignment(maker_id=chosen_maker.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=[f"{chosen_maker.maker_id} can fulfil {qty} units within capacity and deadline{est_suffix}."],
            gaps=single_gaps,
            is_estimated=chosen_cap.is_estimated,
            estimated_days_range=chosen_range,
            exclusions=exclusions,
        )

    # Divisible split across at most two compatible same-skill workshops
    over_budget_split: tuple[int, Maker, _ResolvedCapability, int, Maker, _ResolvedCapability, int] | None = None
    if brief.divisible and len(eligible) >= 2:
        best_split: tuple[int, Maker, _ResolvedCapability, int, Maker, _ResolvedCapability, int] | None = None
        for i in range(len(eligible)):
            for j in range(i + 1, len(eligible)):
                first, first_cap = eligible[i]
                second, second_cap = eligible[j]
                if _norm(first.skill) != _norm(second.skill):
                    continue
                q1 = min(qty, first_cap.available_units or 0)
                rem = qty - q1
                q2 = min(rem, second_cap.available_units or 0)
                if q1 + q2 != qty or q1 <= 0 or q2 <= 0:
                    continue
                total = q1 * (first_cap.unit_price_lkr or 0) + q2 * (second_cap.unit_price_lkr or 0)
                candidate_split = (total, first, first_cap, q1, second, second_cap, q2)
                if brief.budget_lkr is not None and total > brief.budget_lkr:
                    if over_budget_split is None or total < over_budget_split[0]:
                        over_budget_split = candidate_split
                elif best_split is None or total < best_split[0]:
                    best_split = candidate_split

        if best_split is not None:
            total, first, c1, q1, second, c2, q2 = best_split
            is_est = c1.is_estimated or c2.is_estimated
            split_gaps = list(gaps)
            if c1.slot_gap:
                split_gaps.append(c1.slot_gap)
            if c2.slot_gap:
                split_gaps.append(c2.slot_gap)
            est_rng = (
                (
                    max(c1.lead_days_min or c1.lead_days or 0, c2.lead_days_min or c2.lead_days or 0),
                    max(c1.lead_days_max or c1.lead_days or 0, c2.lead_days_max or c2.lead_days or 0),
                )
                if is_est
                else None
            )
            split_status = "needs_confirmation" if (c1.slot_gap or c2.slot_gap) else "feasible"
            return Assessment(
                status=split_status,
                plan_type="split",
                assignments=[
                    Assignment(maker_id=first.maker_id, quantity=q1),
                    Assignment(maker_id=second.maker_id, quantity=q2),
                ],
                indicative_total_lkr=total,
                reasons=[f"Compatible split across {first.maker_id} ({q1}) and {second.maker_id} ({q2})."],
                gaps=split_gaps,
                is_estimated=is_est,
                estimated_days_range=est_rng,
                exclusions=exclusions,
            )

    if capable_singles:
        cheapest_single, cheapest_cap = capable_singles[0]
        single_total = qty * (cheapest_cap.unit_price_lkr or 0)
        if over_budget_split is None or single_total <= over_budget_split[0]:
            msg = f"Indicative total LKR {single_total:,} exceeds budget LKR {brief.budget_lkr:,}."
            return Assessment(
                status="infeasible",
                plan_type="single",
                assignments=[Assignment(maker_id=cheapest_single.maker_id, quantity=qty)],
                indicative_total_lkr=single_total,
                reasons=[msg],
                gaps=gaps,
                is_estimated=cheapest_cap.is_estimated,
                estimated_days_range=_cap_range(cheapest_cap),
                exclusions=[*exclusions, RejectionReason(maker_id=cheapest_single.maker_id, code="OVER_BUDGET", reason=msg)],
            )

    if over_budget_split is not None:
        total, first, c1, q1, second, c2, q2 = over_budget_split
        msg = f"Combined split total LKR {total:,} exceeds budget LKR {brief.budget_lkr:,}."
        return Assessment(
            status="infeasible",
            plan_type="split",
            assignments=[
                Assignment(maker_id=first.maker_id, quantity=q1),
                Assignment(maker_id=second.maker_id, quantity=q2),
            ],
            indicative_total_lkr=total,
            reasons=[msg],
            gaps=gaps,
            is_estimated=c1.is_estimated or c2.is_estimated,
            exclusions=[*exclusions, RejectionReason(maker_id="split", code="OVER_BUDGET", reason=msg)],
        )

    if brief.divisible and any(
        _resolve_capability(m, brief, offerings_by_maker, bookings_by_maker=bookings_by_maker, reference_date=reference_date).available_units is None
        or _resolve_capability(m, brief, offerings_by_maker, bookings_by_maker=bookings_by_maker, reference_date=reference_date).unit_price_lkr is None
        or _resolve_capability(m, brief, offerings_by_maker, bookings_by_maker=bookings_by_maker, reference_date=reference_date).lead_days is None
        for m in selected
    ):
        return Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[Assignment(maker_id=primary.maker_id, quantity=primary_cap.available_units)],
            indicative_total_lkr=None,
            reasons=[
                f"{primary.maker_id} covers {primary_cap.available_units} of {qty} units; partner capacity/price requires confirmation."
            ],
            gaps=gaps,
            is_estimated=primary_cap.is_estimated,
            estimated_days_range=primary_range,
            exclusions=exclusions,
        )

    largest_maker, largest_cap = max(eligible, key=lambda item: item[1].available_units or 0)
    shortfall = max(0, qty - (largest_cap.available_units or 0))
    msg = f"Requested quantity {qty} exceeds available workshop capacity (shortfall of {shortfall} units)."
    return Assessment(
        status="infeasible",
        plan_type=None,
        assignments=[],
        indicative_total_lkr=None,
        reasons=[msg],
        gaps=gaps,
        is_estimated=largest_cap.is_estimated,
        estimated_days_range=_cap_range(largest_cap),
        exclusions=[*exclusions, RejectionReason(maker_id=largest_maker.maker_id, code="SHORTFALL", reason=msg)],
    )


def apply_firm_material_guard(
    brief: Brief,
    assessment: Assessment,
    catalogue: list[Maker],
    *,
    offerings: list[OfferingSpec] | None = None,
    pathway: PathwaySpec | None = None,
) -> Assessment:
    """Block 'feasible' and require buyer approval whenever a plan substitutes a firm requested material."""
    if not brief.strict_material or not assessment.assignments:
        return assessment

    requested = extract_requested_materials(brief)
    if not requested:
        return assessment

    by_id = {m.maker_id: m for m in catalogue}
    off_by_maker: dict[str, list[OfferingSpec]] = {}
    for off in offerings or []:
        off_by_maker.setdefault(off.maker_id, []).append(off)

    offered_materials: list[str | None] = []
    for assignment in assessment.assignments:
        maker = by_id.get(assignment.maker_id)
        if maker is None:
            continue
        off = _pick_offering(maker, brief, off_by_maker.get(maker.maker_id, []))
        mat = off.material if (off is not None and off.material) else maker.material
        if mat:
            offered_materials.append(mat)
    if pathway is not None and pathway.material and not offered_materials:
        offered_materials.append(pathway.material)

    subs = detect_material_substitution(
        requested,
        offered_materials,
        explicit_material=brief.material,
    )
    if pathway is not None:
        for existing in pathway.substitutions:
            if existing not in subs:
                subs.append(existing)

    if not subs:
        return assessment

    new_status = "needs_confirmation" if assessment.status == "feasible" else assessment.status
    warn_gaps = list(assessment.gaps)
    for sub in subs:
        if sub not in warn_gaps:
            warn_gaps.append(sub)

    new_reasons = list(assessment.reasons)
    approval_note = f"Buyer approval required for material substitution: {'; '.join(subs)}"
    if approval_note not in new_reasons:
        new_reasons.append(approval_note)

    return assessment.model_copy(
        update={
            "status": new_status,
            "substitutions": subs,
            "requires_buyer_approval": True,
            "gaps": warn_gaps,
            "reasons": new_reasons,
        }
    )


def assess(
    brief: Brief,
    candidates: list[Candidate],
    catalogue: list[Maker],
    *,
    offerings: list[OfferingSpec] | None = None,
    pathways: list[PathwaySpec] | None = None,
    bookings: list[BookingSpec] | None = None,
    reference_date: date | None = None,
) -> Assessment:
    """Deterministically evaluate capacity (fixed/rate/est), booked date ranges, lead ranges, splits, and pathways."""
    offerings_by_maker: dict[str, list[OfferingSpec]] = {}
    for off in offerings or []:
        offerings_by_maker.setdefault(off.maker_id, []).append(off)
    bookings_by_maker: dict[str, list[BookingSpec]] = {}
    for bk in bookings or []:
        bookings_by_maker.setdefault(bk.maker_id, []).append(bk)

    if not pathways or len(pathways) <= 1:
        single_pw = pathways[0] if pathways and len(pathways) == 1 else None
        eval_brief = (
            brief.model_copy(update={"material": single_pw.material})
            if single_pw is not None
            and single_pw.material is not None
            and len(single_pw.required_skills) == 1
            and (brief.material is None or bool(single_pw.substitutions))
            else brief
        )
        single_res = _assess_single_pool(
            eval_brief,
            candidates,
            catalogue,
            offerings_by_maker,
            bookings_by_maker=bookings_by_maker,
            reference_date=reference_date,
        )
        single_res = apply_firm_material_guard(
            brief,
            single_res,
            catalogue,
            offerings=offerings,
            pathway=single_pw,
        )
        if single_pw is not None:
            opt = {
                "pathway_id": single_pw.pathway_id,
                "label": single_pw.label,
                "material": single_pw.material,
                "required_skills": single_pw.required_skills,
                "covered_skills": single_pw.covered_skills,
                "uncovered_skills": single_pw.uncovered_skills,
                "coverage_ratio": single_pw.coverage_ratio,
                "status": single_res.status,
                "plan_type": single_res.plan_type,
                "assignments": [a.model_dump() for a in single_res.assignments],
                "indicative_total_lkr": single_res.indicative_total_lkr,
                "is_estimated": single_res.is_estimated,
                "estimated_days_range": list(single_res.estimated_days_range) if single_res.estimated_days_range else None,
                "reasons": single_res.reasons,
                "gaps": single_res.gaps,
                "exclusions": [e.model_dump() for e in single_res.exclusions],
                "substitutions": single_res.substitutions,
                "requires_buyer_approval": single_res.requires_buyer_approval,
            }
            return single_res.model_copy(
                update={
                    "selected_pathway_id": single_pw.pathway_id,
                    "selectable_options": [opt],
                    "uncovered_tasks": list(single_pw.uncovered_skills),
                }
            )
        return single_res

    cand_by_id = {c.maker_id: c for c in candidates}
    evaluated: list[tuple[tuple, PathwaySpec, Assessment, dict]] = []
    all_exclusions: list[RejectionReason] = []

    for pw in pathways:
        pw_cands = [cand_by_id[mid] for mid in pw.candidate_ids if mid in cand_by_id]
        has_alt_mat = pw.material is not None and (
            brief.material is None
            or not _material_compatible(brief.material, pw.material)
            or bool(pw.substitutions)
        )
        pw_brief = (
            brief.model_copy(update={"material": pw.material})
            if has_alt_mat and len(pw.required_skills) == 1
            else brief
        )
        if not pw_cands:
            pw_assess = Assessment(
                status="needs_confirmation",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=[f"No eligible workshop currently covers {', '.join(pw.uncovered_skills or pw.required_skills)}."],
                gaps=[f"Invite or onboard a maker covering: {', '.join(pw.uncovered_skills or pw.required_skills)}."],
                uncovered_tasks=list(pw.uncovered_skills),
                selected_pathway_id=pw.pathway_id,
            )
        else:
            pw_assess = _assess_single_pool(
                pw_brief,
                pw_cands,
                catalogue,
                offerings_by_maker,
                bookings_by_maker=bookings_by_maker,
                reference_date=reference_date,
            )
            if pw.uncovered_skills:
                missing_note = f"Uncovered route skill(s): {', '.join(pw.uncovered_skills)}."
                pw_assess = pw_assess.model_copy(
                    update={
                        "status": "needs_confirmation" if pw_assess.status == "feasible" else pw_assess.status,
                        "gaps": [*pw_assess.gaps, missing_note],
                        "uncovered_tasks": list(pw.uncovered_skills),
                    }
                )
            pw_assess = apply_firm_material_guard(
                brief,
                pw_assess,
                catalogue,
                offerings=offerings,
                pathway=pw,
            )
        all_exclusions.extend(pw_assess.exclusions)
        opt = {
            "pathway_id": pw.pathway_id,
            "label": pw.label,
            "material": pw.material,
            "required_skills": pw.required_skills,
            "covered_skills": pw.covered_skills,
            "uncovered_skills": pw.uncovered_skills,
            "coverage_ratio": pw.coverage_ratio,
            "status": pw_assess.status,
            "plan_type": pw_assess.plan_type,
            "assignments": [a.model_dump() for a in pw_assess.assignments],
            "indicative_total_lkr": pw_assess.indicative_total_lkr,
            "is_estimated": pw_assess.is_estimated,
            "estimated_days_range": list(pw_assess.estimated_days_range) if pw_assess.estimated_days_range else None,
            "reasons": pw_assess.reasons,
            "gaps": pw_assess.gaps,
            "exclusions": [e.model_dump() for e in pw_assess.exclusions],
            "substitutions": pw_assess.substitutions,
            "requires_buyer_approval": pw_assess.requires_buyer_approval,
        }
        status_rank = 0 if pw_assess.status == "feasible" else (1 if pw_assess.status == "needs_confirmation" else 2)
        full_cov_rank = 0 if pw.coverage_ratio >= 1.0 else 1
        sub_rank = 1 if pw_assess.requires_buyer_approval else 0
        cost_rank = pw_assess.indicative_total_lkr if pw_assess.indicative_total_lkr is not None else 10**9
        evaluated.append(
            ((full_cov_rank, status_rank, sub_rank, -pw.coverage_ratio, cost_rank, pw.pathway_id), pw, pw_assess, opt)
        )

    evaluated.sort(key=lambda item: item[0])
    _, best_pw, best_assess, _ = evaluated[0]
    selectable_options = [item[3] for item in evaluated]
    return best_assess.model_copy(
        update={
            "selectable_options": selectable_options,
            "selected_pathway_id": best_pw.pathway_id,
            "uncovered_tasks": list(best_pw.uncovered_skills),
            "exclusions": all_exclusions or best_assess.exclusions,
        }
    )


def assess_with_revision(
    brief: Brief,
    candidates: list[Candidate],
    catalogue: list[Maker],
    *,
    offerings: list[OfferingSpec] | None = None,
    pathways: list[PathwaySpec] | None = None,
    bookings: list[BookingSpec] | None = None,
    reference_date: date | None = None,
) -> FeasibilityOutcome:
    """Assess candidates/pathways and return an explicit revision reason alongside final status."""
    result = assess(
        brief,
        candidates,
        catalogue,
        offerings=offerings,
        pathways=pathways,
        bookings=bookings,
        reference_date=reference_date,
    )
    return FeasibilityOutcome(
        assessment=result,
        revision_reason=_derive_revision_reason(brief, result),
        final_status=result.status,
    )
