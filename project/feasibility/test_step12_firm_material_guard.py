"""Step 12 tests: Firm buyer material constraint guard and mandatory approval on substitutions."""
from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.graph_runner import run_makewise_graph
from project.api.schemas import (
    MakerCapabilities,
    MakerPublicOut,
    ShowcaseWorkOut,
)
from project.api.store import MemoryStore, get_store
from project.contracts.models import Brief, Candidate, Maker, PathwaySpec
from project.discovery import discover
from project.feasibility import assess
from project.main import app


def test_assess_blocks_feasible_and_requires_approval_when_brass_substituted_for_acrylic():
    brass_maker = Maker(
        maker_id="brass-studio",
        skill="Metalwork",
        material="brass",
        evidence_id="w-brass",
        sample="Forged brass awards",
        available_units=60,
        unit="piece",
        lead_days=10,
        unit_price_lkr=1100,
    )
    acrylic_maker = Maker(
        maker_id="acrylic-studio",
        skill="Acrylic fabrication",
        material="acrylic",
        evidence_id="w-acrylic",
        sample="Laser-cut acrylic awards",
        available_units=100,
        unit="piece",
        lead_days=4,
        unit_price_lkr=700,
    )
    cands = [
        Candidate(maker_id="brass-studio", evidence_ids=["w-brass"], reason="Metalwork: Forged brass awards", missing=[]),
        Candidate(
            maker_id="acrylic-studio",
            evidence_ids=["w-acrylic"],
            reason="Acrylic fabrication: Laser-cut acrylic awards",
            missing=[],
        ),
    ]
    pathways = [
        PathwaySpec(
            pathway_id="p-metal-1skill",
            label="1-Skill Brushed Brass",
            material="brass",
            required_skills=["Metalwork"],
            covered_skills=["Metalwork"],
            coverage_ratio=1.0,
            candidate_ids=["brass-studio"],
        ),
        PathwaySpec(
            pathway_id="p-acrylic-1skill",
            label="1-Skill Polished Acrylic",
            material="acrylic",
            required_skills=["Acrylic fabrication"],
            covered_skills=["Acrylic fabrication"],
            coverage_ratio=1.0,
            candidate_ids=["acrylic-studio"],
        ),
    ]

    # Firm brass brief with tight 6d deadline: brass fails deadline, fallback switches to acrylic -> blocked from 'feasible'
    guarded = assess(
        Brief(
            idea="50 forged brass event awards",
            quantity=50,
            unit="piece",
            material="brass",
            deadline_days=6,
            budget_lkr=45000,
            strict_material=True,
        ),
        cands,
        [brass_maker, acrylic_maker],
        pathways=pathways,
    )
    assert guarded.selected_pathway_id == "p-acrylic-1skill"
    assert guarded.status == "needs_confirmation"
    assert guarded.requires_buyer_approval is True
    assert guarded.substitutions
    assert "brass" in guarded.substitutions[0].lower()
    assert "acrylic" in guarded.substitutions[0].lower()
    assert any("buyer approval" in r.lower() for r in guarded.reasons)

    # Same idea with strict_material=False permits direct 'feasible' when buyer allows material flexibility
    flexible = assess(
        Brief(
            idea="50 forged brass event awards",
            quantity=50,
            unit="piece",
            material="brass",
            deadline_days=6,
            budget_lkr=45000,
            strict_material=False,
        ),
        cands,
        [brass_maker, acrylic_maker],
        pathways=pathways,
    )
    assert flexible.status == "feasible"
    assert flexible.requires_buyer_approval is False


def test_langgraph_revision_from_tight_brass_to_acrylic_blocks_silent_feasible():
    catalogue_public = [
        MakerPublicOut(
            id="brass-studio",
            display_name="Pettah Brass Craft",
            craft="Metalwork",
            locality="Colombo 11",
            services="Forged brass event ornaments and awards",
            bio="Handmade forged brass medallions.",
            capabilities=MakerCapabilities(
                skill="Metalwork",
                material="brass",
                unit="piece",
                available_units=60,
                lead_days=10,
                unit_price_lkr=1100,
            ),
            works=[
                ShowcaseWorkOut(
                    id="w-brass",
                    maker_id="brass-studio",
                    kind="Product",
                    title="Forged brass award",
                    description="Hand-forged brass trophy for corporate events.",
                )
            ],
        ),
        MakerPublicOut(
            id="acrylic-express",
            display_name="Quick Laser Studio",
            craft="Acrylic fabrication",
            locality="Colombo 03",
            services="Fast laser-cut clear acrylic awards",
            bio="4-day turnaround laser-cut engraved acrylic trophies.",
            capabilities=MakerCapabilities(
                skill="Acrylic fabrication",
                material="acrylic",
                unit="piece",
                available_units=120,
                lead_days=4,
                unit_price_lkr=700,
            ),
            works=[
                ShowcaseWorkOut(
                    id="w-acrylic",
                    maker_id="acrylic-express",
                    kind="Product",
                    title="Laser-cut acrylic award",
                    description="Engraved clear acrylic trophy cut to spec in 4 days.",
                )
            ],
        ),
    ]

    brief = Brief(
        idea="50 forged brass event awards",
        quantity=50,
        unit="piece",
        material="brass",
        deadline_days=6,
        budget_lkr=45000,
        strict_material=True,
    )

    # Simulate Agent 2 proposing brass on pass 1 (fails 10d > 6d in Agent 3 -> triggers bounded revision),
    # then switching to acrylic on pass 2 during revision.
    def revision_swapping_discover(cur_brief, cur_cat, feedback=None, **_kwargs):
        if feedback is None:
            return discover(cur_brief.model_copy(update={"deadline_days": None}), cur_cat, None)
        return discover(cur_brief, cur_cat, feedback)

    res, trace = run_makewise_graph(
        brief,
        catalogue_public,
        discover_fn=revision_swapping_discover,
    )
    assert res.assessment is not None
    assert res.assessment.status == "needs_confirmation"
    assert res.assessment.requires_buyer_approval is True
    assert res.assessment.substitutions
    assert any("Substitution approval required" in line for line in trace)
    assess_msgs = [m for m in res.agent_messages if m.get("action") == "assess_pathways"]
    assert assess_msgs[-1]["requires_buyer_approval"] is True


def test_browse_discovery_plan_exposes_substitution_approval_flags():
    store = MemoryStore()
    settings = Settings(
        web_origin="http://localhost:5173",
        database_url="",
        firebase_project_id="",
        google_application_credentials="",
        model_provider="fixture",
        allow_local_dev_auth=True,
    )
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)
    try:
        # Even when material dropdown is unset but brief text specifies 'brass', substituting acrylic requires buyer approval
        maker_headers = {"Authorization": "Bearer dev:dev-maker-paint"}
        client.post(
            "/api/v1/makers/me/works",
            headers=maker_headers,
            json={
                "kind": "Product",
                "title": "Laser-cut acrylic award",
                "description": "Engraved clear acrylic award cut in 4 days.",
            },
        )
        client.post(
            "/api/v1/makers/me/offerings",
            headers=maker_headers,
            json={
                "title": "Fast acrylic awards",
                "offering_kind": "rate",
                "skill": "Acrylic fabrication",
                "material": "acrylic",
                "unit": "piece",
                "daily_rate": 20,
                "available_units": 80,
                "lead_days_min": 3,
                "lead_days_max": 4,
                "unit_price_lkr": 750,
            },
        )
        plan = client.post(
            "/api/v1/discovery/plan",
            json={
                "brief": {
                    "idea": "50 forged brass event awards",
                    "quantity": 50,
                    "unit": "piece",
                    "deadline_days": 7,
                    "budget_lkr": 45000,
                }
            },
        )
        assert plan.status_code == 200
        assessment = plan.json()["result"]["assessment"]
        assert assessment["status"] == "needs_confirmation"
        assert assessment["requires_buyer_approval"] is True
        assert assessment["substitutions"]
    finally:
        app.dependency_overrides.clear()
