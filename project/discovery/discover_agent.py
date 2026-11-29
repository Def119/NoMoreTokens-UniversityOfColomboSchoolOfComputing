"""Discovery and Evidence Agent implementation for Role B."""
from functools import lru_cache
import re

from pydantic import BaseModel, Field

from project.contracts.models import (
    Assignment,
    Brief,
    Candidate,
    DiscoveryResult,
    IndexedTag,
    Maker,
    PathwaySpec,
)
from project.discovery.catalogue import CatalogueEntry, PILOT_CATALOGUE
from project.discovery.indexer import extract_and_verify_tags
from project.discovery.model_adapter import interpret_brief
from project.discovery.pathways import (
    compute_history_alignment,
    decompose_pathways,
    detect_material_substitution,
    extract_exclusions,
    extract_query_profile,
    extract_requested_materials,
    is_term_excluded,
)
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


_MATERIAL_FAMILIES = (
    {"metal", "steel", "brass", "iron", "aluminum", "copper"},
    {"wood", "timber", "oak", "mahogany", "teak"},
)


def _material_compatible(requested: str | None, offered: str | None) -> bool:
    if not requested or not offered:
        return True
    req = _norm(requested)
    off = _norm(offered)
    if req in off or off in req:
        return True
    # Only broad family super-terms ("metal", "wood") match concrete sub-materials;
    # sibling concrete materials (e.g. "steel" vs "brass") stay distinct unless requested broadly.
    for family in _MATERIAL_FAMILIES:
        broad = "metal" if "metal" in family else "wood"
        if (req == broad and off in family) or (off == broad and req in family):
            return True
    return False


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
        {"acrylic", "acrylic fabrication", "perspex", "plexi"},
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
    maker_tags: list[IndexedTag],
    work_kinds: dict[str, str],
    query_domain: str,
    query_tokens: set[str],
    maker_exposure: int,
    max_exposure: int,
) -> tuple[float, dict[str, float], float, int]:
    # 1. Workmanship & Portfolio-History Alignment (30%)
    primary_skill_hit = any(_skill_matches_task(maker.skill, t) for t in matched_tasks)
    task_coverage = len(matched_tasks) / max(1, total_tasks)
    skill_match = min(1.0, (0.65 if primary_skill_hit else 0.30) + 0.35 * task_coverage)
    history_alignment, evidence_depth, matched_projects = compute_history_alignment(
        query_domain,
        query_tokens,
        maker_tags,
        work_kinds=work_kinds,
    )
    workmanship = round(0.35 * skill_match + 0.40 * history_alignment + 0.25 * evidence_depth, 4)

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
    if max_exposure > 0:
        opportunity = max(0.0, 1.0 - (maker_exposure / max_exposure))
    else:
        opportunity = 0.5

    total = round(
        WEIGHT_WORKMANSHIP * workmanship
        + WEIGHT_AFFORDABILITY * affordability
        + WEIGHT_REPUTATION * reputation
        + WEIGHT_CAPACITY_LEAD * capacity_lead
        + WEIGHT_LOCAL * local
        + WEIGHT_OPPORTUNITY * opportunity,
        4,
    )
    breakdown = {
        "total": total,
        "workmanship": workmanship,
        "skill_match": round(skill_match, 4),
        "history_alignment": history_alignment,
        "evidence_depth": evidence_depth,
        "affordability": round(affordability, 4),
        "reputation": round(reputation, 4),
        "capacity_lead": round(capacity_lead, 4),
        "local": round(local, 4),
        "opportunity": round(opportunity, 4),
    }
    return total, breakdown, history_alignment, matched_projects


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
    work_kinds: dict[str, str] | None = None,
    exposure_counts: dict[str, int] | None = None,
    per_skill_limit: int | None = None,
    use_indexed_alignment: bool = True,
) -> DiscoveryResult:
    """Decompose brief into OR/AND pathways, match pre-indexed tags, apply exclusions, and score history alignment."""
    meta_by_id = {e.maker_id: e for e in PILOT_CATALOGUE}
    effective_kinds = {w.id: w.kind for e in PILOT_CATALOGUE for w in e.works}
    if work_kinds:
        effective_kinds.update(work_kinds)

    active_tags = (
        indexed_tags
        if indexed_tags is not None
        else (list(_pilot_indexed_tags()) if use_indexed_alignment else [])
    )
    tags_by_maker: dict[str, list[IndexedTag]] = {}
    if use_indexed_alignment:
        for tag in active_tags:
            tags_by_maker.setdefault(tag.maker_id, []).append(tag)

    exclusion_labels, blocked_terms = extract_exclusions(brief.idea)
    query_domain, query_tokens = extract_query_profile(brief.idea)

    query_parts = [brief.idea]
    if brief.material:
        query_parts.append(brief.material)
    if brief.unit:
        query_parts.append(brief.unit)
    # Query-time call decomposes only the buyer's brief; maker evidence comes from indexed tags.
    interp, _ = interpret_brief(" ".join(query_parts), [])

    fb_lower_early = (feedback or "").casefold()
    allow_fallback_pathways = (
        ("deadline_exceeded" in fb_lower_early or "over_budget" in fb_lower_early or "exceed" in fb_lower_early)
        and (bool(brief.material) or not brief.strict_material)
    )
    pathway_templates, active_tasks = decompose_pathways(
        brief,
        interp.tasks,
        blocked_terms,
        allow_material_fallback=allow_fallback_pathways,
    )

    questions: list[str] = []
    if interp.question and not active_tasks:
        questions.append(interp.question)

    if not active_tasks:
        return DiscoveryResult(
            questions=questions or [
                "What product, materials, dimensions, quantity, budget, or deadline do you have in mind?"
            ],
            candidates=[],
            exclusions=exclusion_labels,
        )

    if len(active_tasks) >= 2 and brief.budget_lkr is None and brief.deadline_days is None and brief.quantity is None:
        questions.append("Could you share approximate dimensions, target budget (LKR), or preferred timeline?")

    # Match decomposed pathway tasks against indexed tags from portfolio_skill_tags.
    evidence_by_maker: dict[str, dict] = {}
    for task in active_tasks:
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

    # Parse revision feedback mode so revisions change ranking / alternatives, not just text.
    fb_lower = (feedback or "").casefold()
    rev_shortfall = "shortfall" in fb_lower or "exceeds available" in fb_lower
    rev_deadline = "deadline_exceeded" in fb_lower or ("exceed" in fb_lower and "deadline" in fb_lower)
    rev_budget = "over_budget" in fb_lower or ("exceed" in fb_lower and "budget" in fb_lower)

    # Enforce mandatory filters + user exclusions before scoring
    maker_by_id = {m.maker_id: m for m in catalogue}

    def _maker_exp(mid: str) -> int:
        if exposure_counts is not None and mid in exposure_counts:
            return exposure_counts[mid]
        meta_row = meta_by_id.get(mid)
        return meta_row.exposure_count if meta_row is not None else 0

    max_exposure = max((_maker_exp(mid) for mid in evidence_by_maker), default=0)
    scored: list[tuple[tuple, Candidate, set[str]]] = []
    excluded_notes: list[str] = []
    excluded_by_task: dict[str, list[str]] = {}
    eligible_tasks: set[str] = set()

    requested_materials = extract_requested_materials(brief) if brief.strict_material else []

    for maker_id, info in evidence_by_maker.items():
        maker = maker_by_id.get(maker_id)
        if maker is None:
            continue
        reason_excluded: str | None = None
        material_mismatch = not _material_compatible(brief.material, maker.material)
        if is_term_excluded(maker.material, blocked_terms) or is_term_excluded(maker.skill, blocked_terms):
            reason_excluded = f"{maker_id} excluded (blocked by buyer constraint: {', '.join(exclusion_labels)})."
        elif material_mismatch and not (rev_deadline or rev_budget):
            reason_excluded = f"{maker_id} excluded (material '{maker.material}' != '{brief.material}')."
        elif material_mismatch and (rev_deadline or rev_budget):
            # Only permit alternative-material fallback if pathway decomposition actively proposed that route (e.g. award alternatives).
            has_alt_route = any(
                tmpl.material and maker.material and _material_compatible(tmpl.material, maker.material)
                for tmpl in pathway_templates
                if len(tmpl.required_skills) == 1
            )
            if not has_alt_route:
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

        maker_tags = tags_by_maker.get(maker_id, []) if use_indexed_alignment else []
        if use_indexed_alignment and not maker_tags:
            maker_tags = [
                extract_and_verify_tags(
                    f"{maker.skill}. {maker.material or ''}",
                    {"id": maker.evidence_id, "maker_id": maker_id, "kind": "Project", "title": maker.sample, "description": maker.sample},
                    maker_id=maker_id,
                    mode="fixture",
                )
            ]

        score, breakdown, history_align, matched_projects = _score_candidate(
            brief=brief,
            maker=maker,
            meta=meta,
            matched_tasks=info["tasks"],
            total_tasks=len(active_tasks),
            maker_tags=maker_tags,
            work_kinds=effective_kinds,
            query_domain=query_domain,
            query_tokens=query_tokens,
            maker_exposure=_maker_exp(maker_id),
            max_exposure=max_exposure,
        )

        reason_text = "; ".join(info["reasons"])
        if feedback:
            if rev_shortfall:
                reason_text = f"{reason_text} (expanded overflow for shortfall; rechecked for: {feedback})"
            elif rev_deadline:
                reason_text = f"{reason_text} (re-ranked fastest lead time; rechecked for: {feedback})"
            elif rev_budget:
                reason_text = f"{reason_text} (re-ranked lowest cost; rechecked for: {feedback})"
            else:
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

        # Build feedback-aware sort key
        if rev_deadline:
            sort_key: tuple = (maker.lead_days if maker.lead_days is not None else 10**6, -score, maker_id)
        elif rev_budget:
            sort_key = (maker.unit_price_lkr if maker.unit_price_lkr is not None else 10**9, -score, maker_id)
        elif rev_shortfall:
            sort_key = (-(maker.available_units or 0), -score, maker_id)
        else:
            sort_key = (-score, maker_id)

        scored.append(
            (
                sort_key,
                Candidate(
                    maker_id=maker_id,
                    evidence_ids=verified_evidence_ids,
                    reason=reason_text,
                    missing=missing,
                    score_breakdown=breakdown,
                    history_alignment_score=history_align,
                    matched_project_count=matched_projects,
                    matched_evidence_titles=list(info.get("titles", [])),
                ),
                set(info["tasks"]),
            )
        )

    scored.sort(key=lambda item: item[0])

    if per_skill_limit is not None and per_skill_limit > 0 and feedback is None:
        capped: list[tuple[tuple, Candidate, set[str]]] = []
        counts_per_task: dict[str, int] = {}
        for item in scored:
            item_tasks = item[2] or {"_general"}
            if any(counts_per_task.get(t, 0) < per_skill_limit for t in item_tasks):
                capped.append(item)
                for t in item_tasks:
                    counts_per_task[t] = counts_per_task.get(t, 0) + 1
        scored = capped

    # Assemble PathwaySpecs with coverage & candidate mappings
    built_pathways: list[PathwaySpec] = []
    primary_pathway_by_maker: dict[str, str] = {}
    for tmpl in pathway_templates:
        covered: list[str] = []
        uncovered: list[str] = []
        pathway_cand_ids: list[str] = []
        for req_skill in tmpl.required_skills:
            skill_hit = False
            for _, cand, cand_tasks in scored:
                maker_obj = maker_by_id[cand.maker_id]
                if not any(_skill_matches_task(t, req_skill) for t in cand_tasks):
                    continue
                maker_materials = [
                    m for m in [maker_obj.material, *(mat for t in tags_by_maker.get(cand.maker_id, []) for mat in t.materials)] if m
                ]
                if tmpl.material and maker_materials and not any(_material_compatible(tmpl.material, mm) for mm in maker_materials):
                    # Allow multi-skill combos on secondary non-matching skills, enforce material on single-material routes
                    if len(tmpl.required_skills) == 1:
                        continue
                skill_hit = True
                if cand.maker_id not in pathway_cand_ids:
                    pathway_cand_ids.append(cand.maker_id)
                primary_pathway_by_maker.setdefault(cand.maker_id, tmpl.pathway_id)
            if skill_hit:
                covered.append(req_skill)
            else:
                uncovered.append(req_skill)

        coverage_ratio = round(len(covered) / max(1, len(tmpl.required_skills)), 4)
        pw_offered_mats = [
            maker_by_id[mid].material
            for mid in pathway_cand_ids
            if mid in maker_by_id and maker_by_id[mid].material
        ]
        if tmpl.material and not pw_offered_mats:
            pw_offered_mats = [tmpl.material]
        pw_subs = (
            detect_material_substitution(
                requested_materials,
                pw_offered_mats,
                explicit_material=brief.material,
            )
            if pathway_cand_ids
            else []
        )
        built_pathways.append(
            PathwaySpec(
                pathway_id=tmpl.pathway_id,
                label=tmpl.label,
                material=tmpl.material,
                required_skills=list(tmpl.required_skills),
                covered_skills=covered,
                uncovered_skills=uncovered,
                coverage_ratio=coverage_ratio,
                candidate_ids=pathway_cand_ids,
                substitutions=pw_subs,
                requires_buyer_approval=bool(pw_subs),
            )
        )

    if rev_deadline or rev_budget:
        # Promote best-covered faster or single-skill lower-cost pathways first during revision.
        built_pathways.sort(
            key=lambda p: (
                -p.coverage_ratio,
                len(p.required_skills) if rev_budget else 0,
                p.pathway_id,
            )
        )

    candidates = [
        cand.model_copy(update={"pathway_id": primary_pathway_by_maker.get(cand.maker_id)})
        for _, cand, _ in scored
    ]

    uncovered_global: list[str] = []
    if not candidates and excluded_notes:
        questions.extend(excluded_notes)
    else:
        for task in active_tasks:
            if task.skill not in eligible_tasks:
                if task.skill in excluded_by_task:
                    questions.append(
                        f"Uncovered task '{task.skill}': {'; '.join(excluded_by_task[task.skill])}"
                    )
                uncovered_global.append(task.skill)

    return DiscoveryResult(
        questions=questions,
        candidates=candidates,
        pathways=built_pathways,
        decomposed_skills=[t.skill for t in active_tasks],
        uncovered_tasks=uncovered_global,
        exclusions=exclusion_labels,
    )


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
