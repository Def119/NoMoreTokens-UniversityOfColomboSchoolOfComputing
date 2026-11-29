"""Step 1 verification tests: contracts, langgraph dependency, and 14-profile seed parity."""
from pathlib import Path

from langgraph.graph import StateGraph

from project.api.store import MemoryStore
from project.contracts.models import (
    Assessment,
    Candidate,
    DiscoveryResult,
    IndexedTag,
    OfferingSpec,
    PathwaySpec,
    RejectionReason,
    SamplePlan,
)
from project.discovery.catalogue import PILOT_CATALOGUE


def test_sample_plan_backward_compatibility():
    sample_path = Path(__file__).with_name("example.json")
    plan = SamplePlan.model_validate_json(sample_path.read_text(encoding="utf-8"))
    assert plan.synthetic is True
    assert plan.assessment.status == "feasible"
    assert plan.assessment.is_estimated is False
    assert plan.assessment.exclusions == []


def test_step1_contract_extensions_roundtrip():
    offering = OfferingSpec(
        offering_id="off-1",
        maker_id="maker-x",
        title="Tote batch",
        offering_kind="rate",
        skill="sewing",
        material="cotton",
        unit="bag",
        daily_rate=100,
        available_units=1000,
        lead_days_min=3,
        lead_days_max=10,
        unit_price_lkr=650,
    )
    tag = IndexedTag(
        maker_id="maker-x",
        item_id="batch",
        domain="textile",
        skills=["sewing"],
        materials=["cotton"],
        keywords=["tote", "market", "sewn"],
    )
    pathway = PathwaySpec(
        pathway_id="p-metal",
        label="Welded metal medallion",
        material="steel",
        required_skills=["metalwork", "finishing"],
        covered_skills=["metalwork"],
        uncovered_skills=["finishing"],
        coverage_ratio=0.5,
        candidate_ids=["forge"],
    )
    cand = Candidate(
        maker_id="forge",
        evidence_ids=["forge:frame"],
        reason="metalwork experience",
        missing=[],
        score_breakdown={"skill": 0.4, "history": 0.3},
        history_alignment_score=0.85,
        matched_project_count=1,
        matched_evidence_titles=["Steel display frame"],
        pathway_id="p-metal",
    )
    disc = DiscoveryResult(
        questions=[],
        candidates=[cand],
        pathways=[pathway],
        decomposed_skills=["metalwork", "finishing"],
    )
    assess = Assessment(
        status="needs_confirmation",
        plan_type="collaboration",
        assignments=[],
        indicative_total_lkr=None,
        reasons=["Partial skill coverage across metal pathway."],
        gaps=["finishing"],
        is_estimated=True,
        estimated_days_range=(7, 14),
        selectable_options=[{"pathway_id": "p-metal", "label": "Welded metal medallion"}],
        uncovered_tasks=["finishing"],
        exclusions=[
            RejectionReason(maker_id="cast", code="material_mismatch", reason="Resin only")
        ],
        selected_pathway_id="p-metal",
    )
    assert offering.daily_rate == 100
    assert tag.skills == ["sewing"]
    assert disc.pathways[0].coverage_ratio == 0.5
    assert assess.is_estimated is True
    assert assess.exclusions[0].code == "material_mismatch"


def test_langgraph_import_and_memory_store_14_profiles():
    assert StateGraph is not None
    store = MemoryStore()
    assert len(store.makers) == 14
    assert len(store.offerings) == 14
    expected_ids = {e.maker_id for e in PILOT_CATALOGUE}
    assert set(store.makers.keys()) == expected_ids
    batch_work = next(w for w in store.makers["maker-x"].works if w.id == "batch")
    assert "sewn run of cotton bags" in batch_work.description.lower()
