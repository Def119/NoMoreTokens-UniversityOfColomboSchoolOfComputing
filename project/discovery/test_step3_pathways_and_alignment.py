"""Step 3 tests: Multi-pathway decomposition, exclusions, cloned-worker history alignment, exposure, and revisions."""
from unittest.mock import patch

from project.contracts.models import Brief, Maker
from project.discovery.catalogue import to_contract_makers
from project.discovery.discover_agent import discover
from project.discovery.indexer import extract_and_verify_tags


def test_cloned_worker_with_award_project_history_outranks_generic_metalworker():
    """Cloned-skill workers are separated deterministically by indexed Project domain history."""
    clone_pro = Maker(
        maker_id="clone-award-pro",
        skill="Metalwork",
        material="steel",
        evidence_id="pro-award-1",
        sample="Corporate excellence metal award",
        available_units=25,
        unit="piece",
        lead_days=10,
        unit_price_lkr=3000,
    )
    clone_generic = Maker(
        maker_id="clone-generic",
        skill="Metalwork",
        material="steel",
        evidence_id="gen-bracket-1",
        sample="Heavy structural steel hinge",
        available_units=25,
        unit="piece",
        lead_days=10,
        unit_price_lkr=3000,
    )
    tags = [
        extract_and_verify_tags(
            "Metalwork studio.",
            {"id": "pro-award-1", "maker_id": "clone-award-pro", "kind": "Project", "title": "Corporate Excellence Metal Award Trophy", "description": "Custom brushed metallic award trophy and engraved plaque."},
            mode="fixture",
        ),
        extract_and_verify_tags(
            "Metalwork studio.",
            {"id": "pro-award-2", "maker_id": "clone-award-pro", "kind": "Project", "title": "Annual Founders Medallion Plaque", "description": "Shiny commemorative metal award forged for gala night."},
            mode="fixture",
        ),
        extract_and_verify_tags(
            "Metalwork studio.",
            {"id": "gen-bracket-1", "maker_id": "clone-generic", "kind": "Product", "title": "Heavy Steel Gate Hinge", "description": "Welded steel structural bracket for gates."},
            mode="fixture",
        ),
    ]
    kinds = {
        "pro-award-1": "Project",
        "pro-award-2": "Project",
        "gen-bracket-1": "Product",
    }

    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        res = discover(
            Brief(idea="I want a custom made shiny award trophy"),
            [clone_generic, clone_pro],
            indexed_tags=tags,
            work_kinds=kinds,
        )

    assert [c.maker_id for c in res.candidates] == ["clone-award-pro", "clone-generic"]
    pro_cand, gen_cand = res.candidates[0], res.candidates[1]
    assert pro_cand.matched_project_count == 2
    assert gen_cand.matched_project_count == 0
    assert (pro_cand.history_alignment_score or 0) > (gen_cand.history_alignment_score or 0)
    assert pro_cand.score_breakdown is not None
    assert pro_cand.score_breakdown["total"] > gen_cand.score_breakdown["total"]  # type: ignore[index]


def test_custom_shiny_award_returns_1_2_and_3_skill_pathways_and_honors_exclusions():
    catalogue = to_contract_makers()
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        full = discover(Brief(idea="I want a custom made shiny award"), catalogue)

    pathway_ids = {p.pathway_id for p in full.pathways}
    skill_counts = {len(p.required_skills) for p in full.pathways}
    assert {1, 2, 3}.issubset(skill_counts)
    assert {"p-acrylic-1skill", "p-metal-1skill", "p-metal-wood-2skill", "p-full-3skill"}.issubset(pathway_ids)
    metal_path = next(p for p in full.pathways if p.pathway_id == "p-metal-1skill")
    assert "ornament-brass" in metal_path.candidate_ids
    assert metal_path.coverage_ratio == 1.0

    # With "no resin", cast & resin pathways are excluded cleanly
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        no_resin = discover(Brief(idea="I want a custom made shiny award, no resin"), catalogue)

    assert "no resin" in no_resin.exclusions
    assert all(p.pathway_id != "p-resin-metal-2skill" for p in no_resin.pathways)
    assert all(c.maker_id != "cast" for c in no_resin.candidates)


def test_feedback_reactive_revisions_change_ranking_strategy():
    m_cheap_slow = Maker(
        maker_id="m-cheap-slow",
        skill="sewing",
        material="cotton",
        evidence_id="w1",
        sample="Cotton bag batch",
        available_units=60,
        unit="bag",
        lead_days=14,
        unit_price_lkr=500,
    )
    m_fast_costly = Maker(
        maker_id="m-fast-costly",
        skill="sewing",
        material="cotton",
        evidence_id="w2",
        sample="Cotton bag batch",
        available_units=120,
        unit="bag",
        lead_days=5,
        unit_price_lkr=900,
    )
    makers = [m_cheap_slow, m_fast_costly]

    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        rev_deadline = discover(
            Brief(idea="100 cotton bags", quantity=100, unit="bag", material="cotton", divisible=True),
            makers,
            feedback="DEADLINE_EXCEEDED: exceeds deadline",
        )
        rev_budget = discover(
            Brief(idea="100 cotton bags", quantity=100, unit="bag", material="cotton", divisible=True),
            makers,
            feedback="OVER_BUDGET: exceeds budget",
        )
        rev_shortfall = discover(
            Brief(idea="100 cotton bags", quantity=100, unit="bag", material="cotton", divisible=True),
            makers,
            feedback="SHORTFALL: capacity shortfall on w1",
        )

    assert rev_deadline.candidates[0].maker_id == "m-fast-costly"
    assert rev_budget.candidates[0].maker_id == "m-cheap-slow"
    assert rev_shortfall.candidates[0].maker_id == "m-fast-costly"
    assert "expanded overflow for shortfall" in rev_shortfall.candidates[0].reason


def test_dynamic_exposure_counts_adjust_opportunity_score():
    catalogue = to_contract_makers()
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        res = discover(
            Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14, divisible=True),
            catalogue,
            exposure_counts={"maker-x": 10, "maker-y": 0, "textile-linen": 2},
        )
    by_id = {c.maker_id: c for c in res.candidates}
    assert by_id["maker-y"].score_breakdown["opportunity"] == 1.0  # type: ignore[index]
    assert by_id["maker-x"].score_breakdown["opportunity"] == 0.0  # type: ignore[index]
