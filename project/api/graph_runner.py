"""Compiled LangGraph 3-Agent orchestrator for MakeWise (Discovery <-> Feasibility)."""
from __future__ import annotations

from datetime import date
import inspect
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from project.api.schemas import MakerPublicOut, RequestRunResult
from project.contracts.models import (
    Assessment,
    BookingSpec,
    Brief,
    Candidate,
    DiscoveryResult,
    IndexedTag,
    Maker,
    OfferingSpec,
)
from project.discovery import discover as default_discover, recheck_split as default_recheck_split
from project.feasibility import assess as default_assess
from project.feasibility.assess_agent import apply_firm_material_guard


class MakeWiseGraphState(TypedDict, total=False):
    brief: Brief
    catalogue_public: list[MakerPublicOut]
    contract_catalogue: list[Maker]
    indexed_tags: list[IndexedTag]
    offerings: list[OfferingSpec]
    bookings: list[BookingSpec]
    reference_date: date | None
    work_kinds: dict[str, str]
    exposure_counts: dict[str, int]
    mode: str
    max_retries: int
    pass1_per_skill_limit: int | None
    use_indexed_alignment: bool
    discover_fn: Any
    assess_fn: Any
    recheck_fn: Any
    discovery: DiscoveryResult | None
    verified_candidates: list[Candidate]
    assessment: Assessment | None
    retry_count: int
    feedback: str | None
    trace: list[str]
    agent_messages: list[dict[str, Any]]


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


def sanitize_candidates(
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


def _invoke_discover(
    state: MakeWiseGraphState,
    feedback: str | None,
) -> DiscoveryResult:
    fn = state.get("discover_fn") or default_discover
    params = inspect.signature(fn).parameters
    kwargs: dict[str, Any] = {}
    if "indexed_tags" in params and "indexed_tags" in state:
        kwargs["indexed_tags"] = state["indexed_tags"]
    if "work_kinds" in params and state.get("work_kinds"):
        kwargs["work_kinds"] = state["work_kinds"]
    if "exposure_counts" in params and state.get("exposure_counts") is not None:
        kwargs["exposure_counts"] = state["exposure_counts"]
    if "per_skill_limit" in params and feedback is None and state.get("pass1_per_skill_limit") is not None:
        kwargs["per_skill_limit"] = state["pass1_per_skill_limit"]
    if "use_indexed_alignment" in params and "use_indexed_alignment" in state:
        kwargs["use_indexed_alignment"] = state["use_indexed_alignment"]
    return fn(state["brief"], state["contract_catalogue"], feedback, **kwargs)


def _invoke_assess(state: MakeWiseGraphState) -> Assessment:
    fn = state.get("assess_fn") or default_assess
    params = inspect.signature(fn).parameters
    kwargs: dict[str, Any] = {}
    discovery = state.get("discovery")
    if "offerings" in params and state.get("offerings"):
        kwargs["offerings"] = state["offerings"]
    if "pathways" in params and discovery is not None and discovery.pathways:
        kwargs["pathways"] = discovery.pathways
    if "bookings" in params and state.get("bookings"):
        kwargs["bookings"] = state["bookings"]
    if "reference_date" in params and state.get("reference_date") is not None:
        kwargs["reference_date"] = state["reference_date"]
    return fn(state["brief"], state["verified_candidates"], state["contract_catalogue"], **kwargs)


def _format_revision_feedback(assessment: Assessment) -> str:
    if assessment.exclusions:
        codes = ", ".join(dict.fromkeys(e.code for e in assessment.exclusions))
        detail = "; ".join(assessment.reasons or [e.reason for e in assessment.exclusions])
        return detail if codes in detail else f"{codes}: {detail}"
    return "; ".join(assessment.reasons)


def _node_decompose_and_retrieve(state: MakeWiseGraphState) -> dict[str, Any]:
    trace = list(state.get("trace", []))
    messages = list(state.get("agent_messages", []))
    discovery = _invoke_discover(state, None)
    trace.append("Agent 2 decomposed the brief and queried indexed portfolio tags.")
    verified = sanitize_candidates(discovery.candidates, state["catalogue_public"], trace)
    messages.append({
        "node": "decompose_and_retrieve",
        "from_agent": "orchestrator",
        "to_agent": "agent2_discovery",
        "action": "decompose_and_retrieve",
        "pathways": len(discovery.pathways),
        "candidates": len(verified),
        "exclusions": list(discovery.exclusions),
    })

    assessment: Assessment | None = None
    if not verified:
        has_constraint_rejection = bool(discovery.decomposed_skills or discovery.exclusions)
        if has_constraint_rejection and discovery.questions:
            trace.append("All skill-matched workshops were excluded by mandatory constraints.")
            assessment = Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=list(discovery.questions),
                gaps=[],
                uncovered_tasks=list(discovery.uncovered_tasks),
            )
            messages.append({
                "node": "decompose_and_retrieve",
                "from_agent": "agent2_discovery",
                "to_agent": "orchestrator",
                "action": "constraint_rejection",
                "reason_code": "CONSTRAINTS_UNMET",
            })
        else:
            trace.append("Agent 2 requested clarifying details before proposing candidates.")

    return {
        "discovery": discovery,
        "verified_candidates": verified,
        "assessment": assessment,
        "trace": trace,
        "agent_messages": messages,
    }


def _route_after_discovery(
    state: MakeWiseGraphState,
) -> Literal["assess_pathways", "finalize_trace"]:
    if not state.get("verified_candidates"):
        return "finalize_trace"
    return "assess_pathways"


def _node_assess_pathways(state: MakeWiseGraphState) -> dict[str, Any]:
    trace = list(state.get("trace", []))
    messages = list(state.get("agent_messages", []))
    discovery = state["discovery"]
    assessment = _invoke_assess(state)

    is_single_and_route = (
        not assessment.selectable_options
        or (
            discovery is not None
            and len(discovery.pathways) == 1
            and discovery.pathways[0].pathway_id == "p-primary"
        )
    )
    if (
        discovery is not None
        and discovery.uncovered_tasks
        and assessment.status == "feasible"
        and is_single_and_route
    ):
        uncovered_reasons = [
            q for q in discovery.questions if q.startswith("Uncovered task ")
        ] or [f"Uncovered skill requirement(s): {', '.join(discovery.uncovered_tasks)}."]
        assessment = assessment.model_copy(
            update={
                "status": "infeasible",
                "reasons": [*assessment.reasons, *uncovered_reasons],
                "uncovered_tasks": list(discovery.uncovered_tasks),
            }
        )

    selected_pw = (
        next((pw for pw in discovery.pathways if pw.pathway_id == assessment.selected_pathway_id), None)
        if discovery is not None and assessment.selected_pathway_id
        else None
    )
    assessment = apply_firm_material_guard(
        state["brief"],
        assessment,
        state["contract_catalogue"],
        offerings=state.get("offerings"),
        pathway=selected_pw,
    )

    retry_num = state.get("retry_count", 0)
    prefix = "Final feasibility check after revision" if retry_num > 0 else "Agent 3 evaluated feasibility"
    trace.append(f"{prefix}: status={assessment.status} ({assessment.plan_type or 'unassigned'}).")
    if assessment.requires_buyer_approval and assessment.substitutions:
        trace.append(f"Substitution approval required: {'; '.join(assessment.substitutions)}")
    messages.append({
        "node": "assess_pathways",
        "from_agent": "agent2_discovery",
        "to_agent": "agent3_feasibility",
        "action": "assess_pathways",
        "status": assessment.status,
        "plan_type": assessment.plan_type,
        "is_estimated": assessment.is_estimated,
        "requires_buyer_approval": assessment.requires_buyer_approval,
        "substitutions": list(assessment.substitutions),
        "pathways_evaluated": len(assessment.selectable_options),
        "rejection_codes": [e.code for e in assessment.exclusions],
    })
    return {
        "assessment": assessment,
        "trace": trace,
        "agent_messages": messages,
    }


def _should_revise(
    state: MakeWiseGraphState,
) -> Literal["revise_shortlist", "recheck_splits", "finalize_trace"]:
    assessment = state.get("assessment")
    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 1)
    if (
        assessment is not None
        and assessment.status == "infeasible"
        and retry_count < max_retries
        and (assessment.reasons or assessment.exclusions)
    ):
        return "revise_shortlist"
    if (
        assessment is not None
        and assessment.plan_type == "split"
        and assessment.assignments
    ):
        return "recheck_splits"
    return "finalize_trace"


def _node_revise_shortlist(state: MakeWiseGraphState) -> dict[str, Any]:
    trace = list(state.get("trace", []))
    messages = list(state.get("agent_messages", []))
    assessment = state["assessment"]
    feedback = _format_revision_feedback(assessment) if assessment is not None else ""
    trace.append(f"Bounded revision requested from discovery: {feedback}")

    revised = _invoke_discover(state, feedback)
    revised_candidates = sanitize_candidates(revised.candidates, state["catalogue_public"], trace)
    reason_codes = [e.code for e in assessment.exclusions] if assessment is not None else []
    messages.append({
        "node": "revise_shortlist",
        "from_agent": "agent3_feasibility",
        "to_agent": "agent2_discovery",
        "action": "bounded_revision",
        "reason_codes": reason_codes,
        "feedback": feedback,
        "revised_candidates": len(revised_candidates),
    })

    updates: dict[str, Any] = {
        "retry_count": state.get("retry_count", 0) + 1,
        "feedback": feedback,
        "trace": trace,
        "agent_messages": messages,
    }
    if revised_candidates:
        updates["discovery"] = revised
        updates["verified_candidates"] = revised_candidates
    return updates


def _route_after_revision(
    state: MakeWiseGraphState,
) -> Literal["assess_pathways", "finalize_trace"]:
    if state.get("verified_candidates"):
        return "assess_pathways"
    return "finalize_trace"


def _node_recheck_splits(state: MakeWiseGraphState) -> dict[str, Any]:
    trace = list(state.get("trace", []))
    messages = list(state.get("agent_messages", []))
    assessment = state["assessment"]
    recheck_fn = state.get("recheck_fn") or default_recheck_split
    if assessment is None or not assessment.assignments:
        return {}

    recheck = recheck_fn(
        state["brief"],
        assessment.assignments,
        state["contract_catalogue"],
        state["verified_candidates"],
    )
    if recheck.approved:
        trace.append(f"Agent 2 rechecked split quality and cost: {' '.join(recheck.reasons)}")
        if recheck.warnings:
            assessment = assessment.model_copy(update={"gaps": [*assessment.gaps, *recheck.warnings]})
    else:
        trace.append(f"Agent 2 split recheck flagged issues: {' '.join(recheck.reasons)}")
        if assessment.status == "feasible":
            new_status = "needs_confirmation" if recheck.combined_cost_lkr is None else "infeasible"
            assessment = assessment.model_copy(
                update={
                    "status": new_status,
                    "reasons": [*assessment.reasons, *recheck.reasons],
                }
            )
    messages.append({
        "node": "recheck_splits",
        "from_agent": "agent3_feasibility",
        "to_agent": "agent2_recheck",
        "action": "recheck_split",
        "approved": recheck.approved,
        "warnings": list(recheck.warnings),
    })
    return {
        "assessment": assessment,
        "trace": trace,
        "agent_messages": messages,
    }


def _node_finalize_trace(state: MakeWiseGraphState) -> dict[str, Any]:
    trace = list(state.get("trace", []))
    messages = list(state.get("agent_messages", []))
    messages.append({
        "node": "finalize_trace",
        "from_agent": "orchestrator",
        "to_agent": "persistence",
        "action": "finalize_run",
        "final_status": state["assessment"].status if state.get("assessment") else "clarifying",
    })
    return {"trace": trace, "agent_messages": messages}


def build_makewise_graph():
    """Compile the MakeWise 3-agent LangGraph StateGraph."""
    graph = StateGraph(MakeWiseGraphState)
    graph.add_node("decompose_and_retrieve", _node_decompose_and_retrieve)
    graph.add_node("assess_pathways", _node_assess_pathways)
    graph.add_node("revise_shortlist", _node_revise_shortlist)
    graph.add_node("recheck_splits", _node_recheck_splits)
    graph.add_node("finalize_trace", _node_finalize_trace)

    graph.add_edge(START, "decompose_and_retrieve")
    graph.add_conditional_edges(
        "decompose_and_retrieve",
        _route_after_discovery,
        {
            "assess_pathways": "assess_pathways",
            "finalize_trace": "finalize_trace",
        },
    )
    graph.add_conditional_edges(
        "assess_pathways",
        _should_revise,
        {
            "revise_shortlist": "revise_shortlist",
            "recheck_splits": "recheck_splits",
            "finalize_trace": "finalize_trace",
        },
    )
    graph.add_conditional_edges(
        "revise_shortlist",
        _route_after_revision,
        {
            "assess_pathways": "assess_pathways",
            "finalize_trace": "finalize_trace",
        },
    )
    graph.add_edge("recheck_splits", "finalize_trace")
    graph.add_edge("finalize_trace", END)
    return graph.compile()


MAKEWISE_GRAPH = build_makewise_graph()


def run_makewise_graph(
    brief: Brief,
    catalogue_public: list[MakerPublicOut],
    *,
    mode: str = "fixture",
    exposure_counts: dict[str, int] | None = None,
    bookings: list[BookingSpec] | None = None,
    reference_date: date | None = None,
    max_retries: int = 1,
    pass1_per_skill_limit: int | None = None,
    use_indexed_alignment: bool = True,
    discover_fn: Any = None,
    assess_fn: Any = None,
    recheck_fn: Any = None,
) -> tuple[RequestRunResult, list[str]]:
    """Invoke the compiled LangGraph orchestrator and return RequestRunResult + trace."""
    initial_state: MakeWiseGraphState = {
        "brief": brief,
        "catalogue_public": catalogue_public,
        "contract_catalogue": to_contract_catalogue(catalogue_public),
        "indexed_tags": [tag for m in catalogue_public for tag in m.indexed_tags] if use_indexed_alignment else [],
        "offerings": [off for m in catalogue_public for off in m.offerings],
        "bookings": list(bookings or []),
        "reference_date": reference_date,
        "work_kinds": {w.id: w.kind for m in catalogue_public for w in m.works},
        "exposure_counts": exposure_counts or {},
        "mode": mode,
        "max_retries": max_retries,
        "pass1_per_skill_limit": pass1_per_skill_limit,
        "use_indexed_alignment": use_indexed_alignment,
        "discover_fn": discover_fn,
        "assess_fn": assess_fn,
        "recheck_fn": recheck_fn,
        "retry_count": 0,
        "trace": [],
        "agent_messages": [],
    }
    final_state = MAKEWISE_GRAPH.invoke(initial_state)
    discovery = final_state.get("discovery") or DiscoveryResult(questions=[], candidates=[])
    assessment = final_state.get("assessment")
    verified_candidates = final_state.get("verified_candidates", [])
    questions = [] if (not verified_candidates and assessment is not None) else list(discovery.questions)

    return (
        RequestRunResult(
            questions=questions,
            candidates=verified_candidates,
            assessment=assessment,
            mode=mode,
            pathways=list(discovery.pathways),
            decomposed_skills=list(discovery.decomposed_skills),
            uncovered_tasks=list(discovery.uncovered_tasks),
            exclusions=list(discovery.exclusions),
            agent_messages=list(final_state.get("agent_messages", [])),
        ),
        list(final_state.get("trace", [])),
    )
