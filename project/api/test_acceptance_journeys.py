"""End-to-end Phase 11-14 acceptance journey tests for Role A."""
from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.schemas import MakerCapabilities, MakerPublicOut, ShowcaseWorkOut
from project.api.store import MemoryStore, get_store
from project.main import app


def _client_with_store(store: MemoryStore | None = None) -> tuple[TestClient, MemoryStore]:
    st = store or MemoryStore()
    settings = Settings(
        web_origin="http://localhost:5173",
        database_url="",
        firebase_project_id="",
        google_application_credentials="",
        model_provider="fixture",
        allow_local_dev_auth=True,
    )
    app.dependency_overrides[get_store] = lambda: st
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), st


def test_journey_1_cafe_commission_two_accounts_and_outcomes():
    """Catalogue -> custom brief -> refine -> approval -> enquiry -> inbox -> reply -> outcomes."""
    client, _ = _client_with_store()
    buyer = {"Authorization": "Bearer dev:dev-buyer-1"}
    wood = {"Authorization": "Bearer dev:dev-maker-wood"}
    paint = {"Authorization": "Bearer dev:dev-maker-paint"}

    try:
        # 1. Maker publishes a new café showcase work; buyer finds it via search
        created_work = client.post(
            "/api/v1/makers/me/works",
            headers=wood,
            json={
                "kind": "Project",
                "title": "Timber menu frame",
                "description": "Custom wooden frame for café wall displays.",
            },
        )
        assert created_work.status_code == 201
        work_id = created_work.json()["id"]

        found = client.get("/api/v1/makers", params={"q": "Timber menu frame"})
        assert found.status_code == 200
        assert [m["id"] for m in found.json()] == ["wood"]

        # 2. Buyer starts with an underspecified café wall idea -> pending/needs_confirmation + questions
        req = client.post(
            "/api/v1/requests",
            headers=buyer,
            json={"brief": {"idea": "I want a painted wooden display for my café wall"}},
        )
        assert req.status_code == 201
        req_data = req.json()
        req_id = req_data["id"]
        assert req_data["result"]["questions"]
        assert req_data["result"]["assessment"]["status"] == "needs_confirmation"
        assert req_data["result"]["assessment"]["plan_type"] == "collaboration"
        cand_ids = {c["maker_id"] for c in req_data["result"]["candidates"]}
        assert {"wood", "paint"}.issubset(cand_ids)

        # Viewing suggestions alone leaves both workshop inboxes empty
        assert client.get("/api/v1/me/enquiries", headers=wood).json() == []
        assert client.get("/api/v1/me/enquiries", headers=paint).json() == []

        # 3. Buyer refines with dimensions, budget, deadline and simulates approval
        refined = client.post(
            f"/api/v1/requests/{req_id}/refine",
            headers=buyer,
            json={
                "extra_notes": "2m x 1m wall",
                "brief_updates": {
                    "idea": "I want a painted wooden display for my café wall",
                    "budget_lkr": 35000,
                    "deadline_days": 14,
                },
            },
        )
        assert refined.status_code == 200
        assert refined.json()["result"]["assessment"]["status"] == "feasible"
        assert refined.json()["result"]["assessment"]["indicative_total_lkr"] == 3350

        approved = client.post(
            f"/api/v1/requests/{req_id}/decision",
            headers=buyer,
            json={"decision": "approved"},
        )
        assert approved.status_code == 200
        assert approved.json()["decision"] == "approved"

        # 4. Buyer sends Information to wood (citing new work) and Quotation to paint
        enq_wood = client.post(
            "/api/v1/enquiries",
            headers=buyer,
            json={
                "makerId": "wood",
                "kind": "Information",
                "idea": refined.json()["brief"]["idea"],
                "workId": work_id,
                "requestId": req_id,
            },
        )
        enq_paint = client.post(
            "/api/v1/enquiries",
            headers=buyer,
            json={
                "makerId": "paint",
                "kind": "Quotation",
                "idea": refined.json()["brief"]["idea"],
                "workId": "mural",
                "requestId": req_id,
            },
        )
        assert enq_wood.status_code == 201
        assert enq_paint.status_code == 201
        paint_id = enq_paint.json()["id"]

        # 5. Maker replies; buyer sees reply and outcomes summary reflects all counts
        reply = client.post(
            f"/api/v1/enquiries/{paint_id}/reply",
            headers=paint,
            json={
                "reply_text": "Botanical mural panel ready in 7 days.",
                "indicative_price_lkr": 14000,
                "terms": "50% deposit",
                "timing": "7 days",
            },
        )
        assert reply.status_code == 200

        sent = client.get("/api/v1/me/enquiries", headers=buyer).json()
        paint_sent = next(x for x in sent if x["id"] == paint_id)
        assert paint_sent["status"] == "replied"
        assert paint_sent["indicative_price_lkr"] == 14000

        outcomes = client.get("/api/v1/outcomes").json()
        assert outcomes["total_requests"] == 1
        assert outcomes["feasible_count"] == 1
        assert outcomes["simulated_approved"] == 1
        assert outcomes["enquiries_sent"] == 2
        assert outcomes["enquiries_replied"] == 1
    finally:
        app.dependency_overrides.clear()


def test_journey_2_and_3_divisible_split_and_unavailable_cases():
    """Divisible 120+80 split, impossible deadline, missing capacity, and vague brief."""
    store = MemoryStore()
    store.makers["missing-cap"] = MakerPublicOut(
        id="missing-cap",
        display_name="Uncertain Forge",
        craft="Metalwork",
        locality="Colombo",
        services="Custom metal brackets",
        bio="Bespoke metal fabrication.",
        capabilities=MakerCapabilities(
            skill="Metalwork",
            material="steel",
            unit="piece",
            available_units=None,
            lead_days=None,
            unit_price_lkr=None,
        ),
        works=[
            ShowcaseWorkOut(
                id="mc-1",
                maker_id="missing-cap",
                kind="Project",
                title="Welded steel bracket",
                description="Welded custom steel bracket.",
            )
        ],
    )
    # Remove known-capacity steel Metalwork makers so missing-cap is the only Metalwork match
    store.makers.pop("forge")
    store.makers.pop("metal-ornament", None)
    client, _ = _client_with_store(store)
    buyer = {"Authorization": "Bearer dev:dev-buyer-1"}

    try:
        # Journey 2: 200 compatible cotton bags in 14 days -> 120 + 80 cheapest split (maker-x + textile-linen)
        split_res = client.post(
            "/api/v1/requests",
            headers=buyer,
            json={
                "brief": {
                    "idea": "200 plain cotton bags",
                    "quantity": 200,
                    "unit": "bag",
                    "material": "cotton",
                    "deadline_days": 14,
                    "budget_lkr": 140000,
                    "divisible": True,
                }
            },
        )
        assert split_res.status_code == 201
        split_assess = split_res.json()["result"]["assessment"]
        assert split_assess["status"] == "feasible"
        assert split_assess["plan_type"] == "split"
        assert split_assess["indicative_total_lkr"] == 132400
        assert {a["maker_id"]: a["quantity"] for a in split_assess["assignments"]} == {
            "maker-x": 120,
            "textile-linen": 80,
        }

        # Journey 3a: Impossible 2-day deadline (all matching studios take longer) -> infeasible, no quote
        infeasible_res = client.post(
            "/api/v1/requests",
            headers=buyer,
            json={
                "brief": {
                    "idea": "60 forged brass ornaments",
                    "quantity": 60,
                    "unit": "piece",
                    "material": "brass",
                    "deadline_days": 2,
                    "budget_lkr": 80000,
                }
            },
        )
        assert infeasible_res.status_code == 201
        assert infeasible_res.json()["result"]["assessment"]["status"] == "infeasible"
        assert infeasible_res.json()["result"]["assessment"]["indicative_total_lkr"] is None

        # Journey 3b: Missing capacity/price -> needs_confirmation, no fabricated quote
        missing_res = client.post(
            "/api/v1/requests",
            headers=buyer,
            json={
                "brief": {
                    "idea": "10 welded steel brackets",
                    "quantity": 10,
                    "unit": "piece",
                    "material": "steel",
                }
            },
        )
        assert missing_res.status_code == 201
        missing_assess = missing_res.json()["result"]["assessment"]
        assert missing_assess["status"] == "needs_confirmation"
        assert missing_assess["indicative_total_lkr"] is None
        assert missing_assess["gaps"]

        # Journey 3c: Vague brief -> clarification questions, no candidates
        vague_res = client.post(
            "/api/v1/requests",
            headers=buyer,
            json={"brief": {"idea": "Something unique for my shop"}},
        )
        assert vague_res.status_code == 201
        assert vague_res.json()["result"]["questions"]
        assert vague_res.json()["result"]["candidates"] == []

        outcomes = client.get("/api/v1/outcomes").json()
        assert outcomes["total_requests"] == 4
        assert outcomes["feasible_count"] == 1
        assert outcomes["infeasible_count"] == 1
        assert outcomes["needs_confirmation_count"] == 1
        assert outcomes["clarifying_count"] == 1
    finally:
        app.dependency_overrides.clear()
