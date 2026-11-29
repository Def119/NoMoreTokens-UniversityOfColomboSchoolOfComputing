"""Discovery and Evidence Agent implementation for Role B."""
from functools import lru_cache
import re

from pydantic import BaseModel, Field

from project.contracts.models import Assignment, Brief, Candidate, DiscoveryResult, IndexedTag, Maker
from project.discovery.catalogue import CatalogueEntry, PILOT_CATALOGUE
from project.discovery.indexer import extract_and_verify_tags
from project.discovery.model_adapter import interpret_brief
from project.discovery.skills import RULES, interpret

# Proposal scoring weights (docs/PROJECT_DETAILS.md)
WEIGHT_WORKMANSHIP = 0.30
WEIGHT_AFFORDABILITY = 0.20
WEIGHT_REPUTATION = 0.15
WEIGHT_CAPACITY_LEAD = 0.20
WEIGHT_LOCAL = 0.10
WEIGHT_OPPORTUNITY = 0.05


def _norm(value: str | None) -> str:
    return (value or "").strip().casefold()


def _material_compatible(requested: str | None, offered: str | None) -> bool:
    if not requested or not offered:
        return True
    req = _norm(requested)
    off = _norm(offered)
    return req in off or off in req


def _unit_compatible(requested: str | None, offered: str | None) -> bool:
    if not requested or not offered:
        return True
    return _norm(requested) == _norm(offered)


def _skill_matches_task(maker_skill: str, task_skill: str) -> bool:
    ms = _norm(maker_skill)
    ts = _norm(task_skill)
    if not ms or not ts:
        return False
    if ms in ts or ts in ms:
        return True
    synonym_groups = (
        {"woodwork", "woodworking", "carpentry"},
        {"painting", "mural", "wall art"},
        {"metalwork", "metal fabrication", "welding"},
        {"resin casting", "epoxy", "sculpture"},
        {"sewing", "stitching", "tailoring"},
    )
    return any(
        any(a in ms for a in group) and any(b in ts for b in group)
        for group in synonym_groups
    )


def _build_sources(
    catalogue: list[Maker],
    meta_by_id: dict[str, CatalogueEntry],
) -> tuple[list[str], list[tuple[str, str, str]]]:
    sources: list[str] = []
    owners: list[tuple[str, str, str]] = []
    for maker in catalogue:
        meta = meta_by_id.get(maker.maker_id)
        if meta is not None:
            sources.append(f"{meta.craft}. {meta.bio}")
            owners.append((maker.maker_id, meta.works[0].id, meta.display_name))
            for work in meta.works:
                sources.append(f"{work.title}. {work.description}")
                owners.append((maker.maker_id, work.id, work.title))
        else:
            sources.append(f"{maker.skill}. {maker.sample}")
            owners.append((maker.maker_id, maker.evidence_id, maker.sample))
    return sources, owners


def _score_candidate(
    brief: Brief,
    maker: Maker,
    meta: CatalogueEntry | None,
    matched_tasks: set[str],
    total_tasks: int,
    evidence_count: int,
    max_exposure: int,
) -> float:
    # 1. Workmanship & fit (30%)
    primary_skill_hit = any(_skill_matches_task(maker.skill, t) for t in matched_tasks)
    task_coverage = len(matched_tasks) / max(1, total_tasks)
    workmanship = min(1.0, (0.55 if primary_skill_hit else 0.25) + 0.25 * task_coverage + 0.1 * min(2, evidence_count))

    # 2. Affordability (20%) - missing price stays neutral (0.5)
    if maker.unit_price_lkr is None:
        affordability = 0.5
    elif brief.budget_lkr is not None and brief.budget_lkr > 0:
        qty = brief.quantity or 1
        est_cost = maker.unit_price_lkr * qty
        affordability = max(0.0, min(1.0, 1.0 - max(0.0, (est_cost - brief.budget_lkr) / brief.budget_lkr)))
        if est_cost <= brief.budget_lkr:
            affordability = max(0.75, 1.0 - 0.25 * (est_cost / brief.budget_lkr))
    else:
        affordability = max(0.2, 1.0 / (1.0 + maker.unit_price_lkr / 10000.0))

    # 3. Reputation & reliability (15%) - missing reviews are neutral (0.5), not penalized
    if meta is not None and meta.rating is not None and meta.review_count > 0:
        reputation = min(1.0, (meta.rating / 5.0) * min(1.0, 0.5 + meta.review_count / 20.0))
    else:
        reputation = 0.5

    # 4. Capacity & lead time (20%)
    cap_score = 0.5
    if maker.available_units is not None:
        qty = brief.quantity or 1
        cap_score = min(1.0, maker.available_units / max(1, qty))
    lead_score = 0.5
    if maker.lead_days is not None:
        if brief.deadline_days is not None and brief.deadline_days > 0:
            lead_score = max(0.1, 1.0 - (maker.lead_days / (brief.deadline_days * 1.5)))
        else:
            lead_score = max(0.2, 1.0 - maker.lead_days / 30.0)
    capacity_lead = 0.5 * cap_score + 0.5 * lead_score

    # 5. Local accessibility (10%)
    if meta is not None:
        local = max(0.1, 1.0 - meta.distance_km / 25.0)
    else:
        local = 0.5

    # 6. Opportunity balance (5%) - bounded boost for lower-exposure eligible makers
    if meta is not None and max_exposure > 0:
        opportunity = 1.0 - (meta.exposure_count / max_exposure)
    else:
        opportunity = 0.5

    return round(
        WEIGHT_WORKMANSHIP * workmanship
        + WEIGHT_AFFORDABILITY * affordability
        + WEIGHT_REPUTATION * reputation
        + WEIGHT_CAPACITY_LEAD * capacity_lead
        + WEIGHT_LOCAL * local
        + WEIGHT_OPPORTUNITY * opportunity,
        4,
    )


@lru_cache(maxsize=1)
def _pilot_indexed_tags() -> tuple[IndexedTag, ...]:
    """Pre-indexed tags for the static pilot catalogue (offline deterministic fixture)."""
    tags: list[IndexedTag] = []
    for entry in PILOT_CATALOGUE:
        maker_text = f"{entry.craft}. {entry.bio}"
        for work in entry.works:
            tags.append(
                extract_and_verify_tags(
                    maker_text,
                    work,
                    maker_id=entry.maker_id,
                    mode="fixture",
                )
            )
    return tuple(tags)


def discover(
    brief: Brief,
    catalogue: list[Maker],
    feedback: str | None = None,
    *,
    indexed_tags: list[IndexedTag] | None = None,
) -> DiscoveryResult:
    """Interpret brief, match pre-indexed tags (no raw portfolio prompt), filter, and cite evidence."""
    meta_by_id = {e.maker_id: e for e in PILOT_CATALOGUE}
    active_tags = indexed_tags if indexed_tags is not None else list(_pilot_indexed_tags())
    tags_by_maker: dict[str, list[IndexedTag]] = {}
    for tag in active_tags:
        tags_by_maker.setdefault(tag.maker_id, []).append(tag)

    query_parts = [brief.idea]
    if brief.material:
        query_parts.append(brief.material)
    if brief.unit:
        query_parts.append(brief.unit)
    # Query-time call decomposes only the buyer's brief; maker evidence comes from indexed tags.
    interp, _ = interpret_brief(" ".join(query_parts), [])

    questions: list[str] = []
    if interp.question:
        questions.append(interp.question)

    if not interp.tasks:
        return DiscoveryResult(
            questions=questions or [
                "What product, materials, dimensions, quantity, budget, or deadline do you have in mind?"
            ],
            candidates=[],
        )

    if len(interp.tasks) >= 2 and brief.budget_lkr is None and brief.deadline_days is None and brief.quantity is None:
        questions.append("Could you share approximate dimensions, target budget (LKR), or preferred timeline?")

    # Match interpreted tasks against indexed tags from portfolio_skill_tags.
    evidence_by_maker: dict[str, dict] = {}
    for task in interp.tasks:
        for maker in catalogue:
            maker_tags = tags_by_maker.get(maker.maker_id, [])
            for tag in maker_tags:
                if not any(_skill_matches_task(s, task.skill) for s in tag.skills):
                    continue
                bucket = evidence_by_maker.setdefault(
                    maker.maker_id,
                    {"evidence_ids": [], "reasons": [], "tasks": set(), "titles": []},
                )
                work_key = tag.item_id
                if work_key and work_key != "_profile" and work_key not in bucket["evidence_ids"]:
                    bucket["evidence_ids"].append(work_key)
                bucket["tasks"].add(task.skill)
                meta = meta_by_id.get(maker.maker_id)
                work_title = (
                    next((w.title for w in meta.works if w.id == work_key), "")
                    if meta is not None
                    else ""
                )
                label = (
                    work_title
                    or (tag.evidence_quotes[0] if tag.evidence_quotes else "")
                    or maker.sample
                )
                if label and label not in bucket["titles"]:
                    bucket["titles"].append(label)
                piece = f"{task.skill}: {label}"
                if piece not in bucket["reasons"]:
                    bucket["reasons"].append(piece)

        # Fallback: direct skill/sample match only for unindexed synthetic makers outside the tag store.
        for maker in catalogue:
            if maker.maker_id in tags_by_maker:
                continue
            skill_hit = _skill_matches_task(maker.skill, task.skill)
            sample_hit = any(
                re.search(pattern, f"{maker.skill}. {maker.sample}", re.I)
                for skill, _, _, pattern in RULES
                if _skill_matches_task(skill, task.skill)
            )
            if skill_hit or sample_hit:
                bucket = evidence_by_maker.setdefault(
                    maker.maker_id,
                    {"evidence_ids": [], "reasons": [], "tasks": set(), "titles": []},
                )
                if maker.evidence_id and maker.evidence_id not in bucket["evidence_ids"]:
                    bucket["evidence_ids"].append(maker.evidence_id)
                bucket["tasks"].add(task.skill)
                if maker.sample and maker.sample not in bucket["titles"]:
                    bucket["titles"].append(maker.sample)
                piece = f"{task.skill}: {maker.sample}"
                if piece not in bucket["reasons"]:
                    bucket["reasons"].append(piece)

    # Enforce mandatory filters before scoring
    maker_by_id = {m.maker_id: m for m in catalogue}
    max_exposure = max(
        (meta_by_id[mid].exposure_count for mid in evidence_by_maker if mid in meta_by_id),
        default=0,
    )
    scored: list[tuple[float, Candidate]] = []
    excluded_notes: list[str] = []
    excluded_by_task: dict[str, list[str]] = {}
    eligible_tasks: set[str] = set()

    for maker_id, info in evidence_by_maker.items():
        maker = maker_by_id.get(maker_id)
        if maker is None:
            continue
        reason_excluded: str | None = None
        if not _material_compatible(brief.material, maker.material):
            reason_excluded = f"{maker_id} excluded (material '{maker.material}' != '{brief.material}')."
        elif not _unit_compatible(brief.unit, maker.unit):
            reason_excluded = f"{maker_id} excluded (unit '{maker.unit}' != '{brief.unit}')."
        elif (
            brief.deadline_days is not None
            and maker.lead_days is not None
            and maker.lead_days > brief.deadline_days
        ):
            reason_excluded = (
                f"{maker_id} excluded (lead time {maker.lead_days}d > {brief.deadline_days}d deadline)."
            )

        if reason_excluded is not None:
            excluded_notes.append(reason_excluded)
            for t in info["tasks"]:
                excluded_by_task.setdefault(t, []).append(reason_excluded)
            continue

        eligible_tasks.update(info["tasks"])

        meta = meta_by_id.get(maker_id)
        missing: list[str] = []
        if maker.material is None:
            missing.append("material compatibility")
        if maker.available_units is None:
            missing.append("available capacity")
        if maker.unit_price_lkr is None:
            missing.append("indicative unit price")
        if maker.lead_days is None:
            missing.append("lead time")
        if meta is not None and (meta.rating is None or meta.review_count == 0):
            missing.append("confirmed reviews")

        score = _score_candidate(
            brief=brief,
            maker=maker,
            meta=meta,
            matched_tasks=info["tasks"],
            total_tasks=len(interp.tasks),
            evidence_count=len(info["evidence_ids"]),
            max_exposure=max_exposure,
        )
        reason_text = "; ".join(info["reasons"])
        if feedback:
            reason_text = f"{reason_text} (rechecked for: {feedback})"

        indexed_item_ids = {t.item_id for t in tags_by_maker.get(maker_id, []) if t.item_id != "_profile"}
        valid_ids = (
            {maker.evidence_id, *indexed_item_ids, *(w.id for w in meta.works)}
            if meta is not None
            else {maker.evidence_id, *indexed_item_ids}
        )
        verified_evidence_ids = [eid for eid in info["evidence_ids"] if eid in valid_ids]
        if not verified_evidence_ids:
            verified_evidence_ids = [maker.evidence_id]

        scored.append(
            (
                score,
                Candidate(
                    maker_id=maker_id,
                    evidence_ids=verified_evidence_ids,
                    reason=reason_text,
                    missing=missing,
                    matched_evidence_titles=list(info.get("titles", [])),
                ),
            )
        )

    scored.sort(key=lambda item: (-item[0], item[1].maker_id))
    candidates = [cand for _, cand in scored]

    if not candidates and excluded_notes:
        questions.extend(excluded_notes)
    else:
        for task in interp.tasks:
            if task.skill not in eligible_tasks and task.skill in excluded_by_task:
                questions.append(
                    f"Uncovered task '{task.skill}': {'; '.join(excluded_by_task[task.skill])}"
                )

    return DiscoveryResult(questions=questions, candidates=candidates)


class SplitRecheckResult(BaseModel):
    approved: bool
    combined_cost_lkr: int | None = None
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def recheck_split(
    brief: Brief,
    assignments: list[Assignment],
    catalogue: list[Maker],
    candidates: list[Candidate],
) -> SplitRecheckResult:
    """Recheck quality consistency, evidence grounding, and combined cost for a proposed split."""
    if not assignments or len(assignments) > 2:
        return SplitRecheckResult(
            approved=False,
            combined_cost_lkr=None,
            reasons=["Split plans may combine at most two compatible workshops."],
        )

    by_id = {m.maker_id: m for m in catalogue}
    cand_by_id = {c.maker_id: c for c in candidates}
    meta_by_id = {e.maker_id: e for e in PILOT_CATALOGUE}
    assigned_makers: list[tuple[Assignment, Maker]] = []
    for assignment in assignments:
        maker = by_id.get(assignment.maker_id)
        if maker is None:
            return SplitRecheckResult(
                approved=False,
                combined_cost_lkr=None,
                reasons=[f"Assigned maker '{assignment.maker_id}' is not in the catalogue."],
            )
        assigned_makers.append((assignment, maker))

    # 1. Process and material consistency across split partners
    skills = {_norm(m.skill) for _, m in assigned_makers}
    if len(skills) > 1:
        return SplitRecheckResult(
            approved=False,
            combined_cost_lkr=None,
            reasons=["Split workshops do not share the same primary craft skill."],
        )
    if len(assigned_makers) == 2:
        m1, m2 = assigned_makers[0][1], assigned_makers[1][1]
        if m1.material and m2.material and not _material_compatible(m1.material, m2.material):
            return SplitRecheckResult(
                approved=False,
                combined_cost_lkr=None,
                reasons=[
                    f"Split material mismatch between {m1.maker_id} ({m1.material}) and {m2.maker_id} ({m2.material})."
                ],
            )

    # 2. Portfolio evidence & quality consistency warnings
    warnings: list[str] = []
    for assignment, maker in assigned_makers:
        cand = cand_by_id.get(maker.maker_id)
        if cand is None or not cand.evidence_ids:
            return SplitRecheckResult(
                approved=False,
                combined_cost_lkr=None,
                reasons=[f"{maker.maker_id} lacks grounded portfolio evidence for the split."],
            )
        meta = meta_by_id.get(maker.maker_id)
        if meta is not None and (meta.rating is None or meta.review_count == 0):
            warnings.append(f"{maker.maker_id}: no confirmed reviews yet; confirm sample quality before ordering.")

    # 3. Combined cost vs budget
    total_cost = 0
    for assignment, maker in assigned_makers:
        if assignment.quantity is None or maker.unit_price_lkr is None:
            return SplitRecheckResult(
                approved=False,
                combined_cost_lkr=None,
                reasons=[f"{maker.maker_id}: indicative unit price or quantity missing for combined cost recheck."],
                warnings=warnings,
            )
        total_cost += assignment.quantity * maker.unit_price_lkr

    if brief.budget_lkr is not None and total_cost > brief.budget_lkr:
        return SplitRecheckResult(
            approved=False,
            combined_cost_lkr=total_cost,
            reasons=[f"Rechecked split cost LKR {total_cost:,} exceeds budget LKR {brief.budget_lkr:,}."],
            warnings=warnings,
        )

    return SplitRecheckResult(
        approved=True,
        combined_cost_lkr=total_cost,
        reasons=[f"Split quality, material consistency, and combined cost (LKR {total_cost:,}) confirmed."],
        warnings=warnings,
    )
