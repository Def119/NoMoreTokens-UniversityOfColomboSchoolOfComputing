"""Step 6 E2E acceptance test: worker offering -> indexed discovery -> pathway selection -> enquiry -> reply -> outcomes."""
from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.store import MemoryStore, get_store
from project.main import app


def test_step6_worker_offering_to_indexed_discovery_pathway_enquiry_and_reply():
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

    wood = {"Authorization": "Bearer dev:dev-maker-wood"}
    buyer = {"Authorization": "Bearer dev:dev-buyer-1"}

    try:
        # 1. Worker adds an acrylic award showcase work and a custom_est offering
        work_res = client.post(
            "/api/v1/makers/me/works",
            headers=wood,
            json={
                "kind": "Project",
                "title": "Laser-cut shiny corporate acrylic award",
                "description": "Custom laser-cut clear acrylic trophy with engraved base.",
            },
        )
        assert work_res.status_code == 201
        work_id = work_res.json()["id"]

        off_res = client.post(
            "/api/v1/makers/me/offerings",
            headers=wood,
            json={
                "title": "Custom laser-cut acrylic awards",
                "offering_kind": "custom_est",
                "skill": "Acrylic fabrication",
                "material": "acrylic",
                "unit": "piece",
                "available_units": 50,
                "lead_days_min": 5,
                "lead_days_max": 9,
                "unit_price_lkr": 3500,
                "est_note": "5-9 days est for custom engraving.",
            },
        )
        assert off_res.status_code == 201

        profile = client.get("/api/v1/makers/me", headers=wood).json()
        work_tag = next(t for t in profile["indexed_tags"] if t["item_id"] == work_id)
        assert "Acrylic fabrication" in work_tag["skills"]
        assert work_tag["domain"] == "awards"

        # 2. Buyer asks for a custom shiny award (no resin) -> sees selectable pathways including covered acrylic
        req_res = client.post(
            "/api/v1/requests",
            headers=buyer,
            json={"brief": {"idea": "I want a custom made shiny award, no resin", "deadline_days": 15, "budget_lkr": 40000}},
        )
        assert req_res.status_code == 201
        req_data = req_res.json()
        req_id = req_data["id"]
        assert "no resin" in req_data["result"]["exclusions"]

        options = req_data["result"]["assessment"]["selectable_options"]
        acrylic_opt = next(o for o in options if o["pathway_id"] == "p-acrylic-1skill")
        assert acrylic_opt["uncovered_skills"] == []
        assert acrylic_opt["status"] in ("feasible", "needs_confirmation")

        # 3. Buyer selects workshop and sends Quotation referencing the indexed award work
        enq_res = client.post(
            "/api/v1/enquiries",
            headers=buyer,
            json={
                "makerId": "wood",
                "kind": "Quotation",
                "idea": req_data["brief"]["idea"],
                "workId": work_id,
                "requestId": req_id,
            },
        )
        assert enq_res.status_code == 201
        enq_id = enq_res.json()["id"]

        # 4. Worker replies with quotation details
        reply_res = client.post(
            f"/api/v1/enquiries/{enq_id}/reply",
            headers=wood,
            json={
                "reply_text": "We can fabricate the engraved acrylic trophy in 6-8 days.",
                "indicative_price_lkr": 3500,
                "timing": "6-8 days est",
                "terms": "50% deposit",
            },
        )
        assert reply_res.status_code == 200
        assert reply_res.json()["status"] == "replied"

        # 5. Outcomes reflects conversion funnel and estimated vs confirmed breakdown
        outcomes = client.get("/api/v1/outcomes").json()
        assert outcomes["total_requests"] == 1
        assert outcomes["enquiries_sent"] == 1
        assert outcomes["enquiries_replied"] == 1
        assert (outcomes["estimated_count"] + outcomes["confirmed_count"]) == 1
    finally:
        app.dependency_overrides.clear()
