"""Role A integration tests covering auth, ownership, catalogue, requests, and enquiries."""
from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.store import MemoryStore, get_store
from project.main import app


def _make_client(firebase_enabled: bool = False) -> tuple[TestClient, MemoryStore]:
    store = MemoryStore()
    settings = Settings(
        web_origin="http://localhost:5173",
        database_url="",
        firebase_project_id="demo-project" if firebase_enabled else "",
        google_application_credentials="",
        model_provider="fixture",
        allow_local_dev_auth=not firebase_enabled,
    )
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), store


def test_public_catalogue_and_maker_publish_flow():
    client, _ = _make_client()
    try:
        # Unauthenticated buyer can browse public catalogue
        res = client.get("/api/v1/makers")
        assert res.status_code == 200
        makers = res.json()
        assert any(m["id"] == "wood" for m in makers)

        # Maker publishes a new project
        created = client.post(
            "/api/v1/makers/me/works",
            headers={"Authorization": "Bearer dev:dev-maker-wood"},
            json={
                "kind": "Project",
                "title": "Carved teak arch",
                "description": "Custom timber arch for an artisanal cafe entrance.",
            },
        )
        assert created.status_code == 201
        work_id = created.json()["id"]

        # Maker updates profile
        patched = client.patch(
            "/api/v1/makers/me",
            headers={"Authorization": "Bearer dev:dev-maker-wood"},
            json={
                "display_name": "Kotte Wood Studio & Joinery",
                "locality": "Sri Jayawardenepura Kotte",
            },
        )
        assert patched.status_code == 200
        assert patched.json()["display_name"] == "Kotte Wood Studio & Joinery"

        # Buyer searches for the newly published project and opens owner
        search = client.get("/api/v1/makers", params={"q": "teak arch", "kind": "Project"})
        assert search.status_code == 200
        hits = search.json()
        assert len(hits) == 1
        assert hits[0]["id"] == "wood"
        assert any(w["id"] == work_id for w in hits[0]["works"])

        # Empty/no-match search returns empty list cleanly
        empty = client.get("/api/v1/makers", params={"q": "nonexistent-craft-xyz"})
        assert empty.status_code == 200
        assert empty.json() == []
    finally:
        app.dependency_overrides.clear()


def test_auth_and_role_boundaries():
    client, _ = _make_client()
    try:
        # Missing / invalid tokens rejected
        assert client.get("/api/v1/me").status_code == 401
        assert client.get("/api/v1/me", headers={"Authorization": "Bearer invalid-token"}).status_code == 401

        # Wrong-role checks: buyer cannot edit maker profile; maker cannot create buyer request
        assert (
            client.get("/api/v1/makers/me", headers={"Authorization": "Bearer dev:dev-buyer-1"}).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/requests",
                headers={"Authorization": "Bearer dev:dev-maker-wood"},
                json={"brief": {"idea": "Wooden shelf"}},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/enquiries",
                headers={"Authorization": "Bearer dev:dev-maker-wood"},
                json={"makerId": "paint", "kind": "Information", "idea": "Test"},
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()


def test_firebase_mode_rejects_local_dev_tokens():
    client, _ = _make_client(firebase_enabled=True)
    try:
        assert client.get("/api/v1/dev/accounts").status_code == 404
        assert (
            client.get("/api/v1/me", headers={"Authorization": "Bearer dev:dev-buyer-1"}).status_code
            == 401
        )
    finally:
        app.dependency_overrides.clear()


def test_buyer_request_refine_decision_and_cross_buyer_isolation():
    client, _ = _make_client()
    try:
        # Buyer 1 submits a custom cafe wall idea
        res = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={"brief": {"idea": "I want a painted wooden display for my cafe wall"}},
        )
        assert res.status_code == 201
        data = res.json()
        req_id = data["id"]
        maker_ids = {c["maker_id"] for c in data["result"]["candidates"]}
        assert {"wood", "paint"}.issubset(maker_ids)
        assert data["result"]["assessment"]["plan_type"] == "collaboration"
        assert data["result"]["assessment"]["status"] == "needs_confirmation"

        # Viewing suggestions alone leaves both inboxes empty
        assert (
            client.get("/api/v1/me/enquiries", headers={"Authorization": "Bearer dev:dev-maker-wood"}).json()
            == []
        )
        assert (
            client.get("/api/v1/me/enquiries", headers={"Authorization": "Bearer dev:dev-maker-paint"}).json()
            == []
        )

        # Buyer 1 refines with budget and deadline
        refined = client.post(
            f"/api/v1/requests/{req_id}/refine",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "answers": {"dimensions": "2m x 1m"},
                "brief_updates": {
                    "idea": "I want a painted wooden display for my cafe wall",
                    "budget_lkr": 35000,
                    "deadline_days": 14,
                },
            },
        )
        assert refined.status_code == 200
        assert "2m x 1m" in refined.json()["brief"]["idea"]

        # Buyer 1 simulates approval
        decided = client.post(
            f"/api/v1/requests/{req_id}/decision",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={"decision": "approved"},
        )
        assert decided.status_code == 200
        assert decided.json()["decision"] == "approved"

        # Buyer 2 cannot read, refine, or approve Buyer 1's request
        assert (
            client.get(f"/api/v1/requests/{req_id}", headers={"Authorization": "Bearer dev:dev-buyer-2"}).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/requests/{req_id}/refine",
                headers={"Authorization": "Bearer dev:dev-buyer-2"},
                json={"extra_notes": "hijack"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/requests/{req_id}/decision",
                headers={"Authorization": "Bearer dev:dev-buyer-2"},
                json={"decision": "approved"},
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()


def test_bag_split_and_infeasible_deadline_assessment():
    client, _ = _make_client()
    try:
        # 200 divisible cotton bags in 14 days -> 120 + 80 split
        split_res = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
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
        assessment = split_res.json()["result"]["assessment"]
        assert assessment["status"] == "feasible"
        assert assessment["plan_type"] == "split"
        assert assessment["indicative_total_lkr"] == 132400
        assert {a["maker_id"]: a["quantity"] for a in assessment["assignments"]} == {
            "maker-x": 120,
            "textile-linen": 80,
        }

        # Impossible 2-day deadline where matching makers have confirmed longer lead times -> infeasible
        bad_res = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "brief": {
                    "idea": "45 stitched canvas aprons",
                    "quantity": 45,
                    "unit": "apron",
                    "material": "canvas",
                    "deadline_days": 2,
                    "budget_lkr": 90000,
                }
            },
        )
        assert bad_res.status_code == 201
        assert bad_res.json()["result"]["assessment"]["status"] == "infeasible"
    finally:
        app.dependency_overrides.clear()


def test_two_workshop_enquiries_isolation_and_reply():
    client, _ = _make_client()
    try:
        # Buyer 1 sends Information to wood and Quotation to paint
        e1 = client.post(
            "/api/v1/enquiries",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "makerId": "wood",
                "kind": "Information",
                "idea": "Oak display shelf for cafe wall",
                "workId": "shelf",
            },
        )
        assert e1.status_code == 201
        e1_id = e1.json()["id"]

        e2 = client.post(
            "/api/v1/enquiries",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "makerId": "paint",
                "kind": "Quotation",
                "idea": "Botanical painted panel for cafe wall",
                "workId": "mural",
            },
        )
        assert e2.status_code == 201
        e2_id = e2.json()["id"]

        # Reject mismatched workId belonging to another maker
        bad_work = client.post(
            "/api/v1/enquiries",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "makerId": "paint",
                "kind": "Information",
                "idea": "Test",
                "workId": "shelf",
            },
        )
        assert bad_work.status_code == 400

        # Each maker sees only its own enquiry
        wood_inbox = client.get(
            "/api/v1/me/enquiries",
            headers={"Authorization": "Bearer dev:dev-maker-wood"},
        ).json()
        paint_inbox = client.get(
            "/api/v1/me/enquiries",
            headers={"Authorization": "Bearer dev:dev-maker-paint"},
        ).json()
        assert [x["id"] for x in wood_inbox] == [e1_id]
        assert [x["id"] for x in paint_inbox] == [e2_id]

        # Cross-maker reply rejected
        cross_reply = client.post(
            f"/api/v1/enquiries/{e2_id}/reply",
            headers={"Authorization": "Bearer dev:dev-maker-wood"},
            json={"reply_text": "Wrong workshop replying"},
        )
        assert cross_reply.status_code == 403

        # Addressed maker replies with indicative LKR quote
        replied = client.post(
            f"/api/v1/enquiries/{e2_id}/reply",
            headers={"Authorization": "Bearer dev:dev-maker-paint"},
            json={
                "reply_text": "We can paint a 2m botanical panel in acrylic.",
                "indicative_price_lkr": 18500,
                "terms": "50% deposit on sketch sign-off",
                "timing": "10 working days",
            },
        )
        assert replied.status_code == 200
        assert replied.json()["status"] == "replied"
        assert replied.json()["indicative_price_lkr"] == 18500

        # Buyer 1 sees the reply; Buyer 2 sees nothing
        b1_sent = client.get(
            "/api/v1/me/enquiries",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
        ).json()
        b2_sent = client.get(
            "/api/v1/me/enquiries",
            headers={"Authorization": "Bearer dev:dev-buyer-2"},
        ).json()
        assert b2_sent == []
        matched = next(x for x in b1_sent if x["id"] == e2_id)
        assert matched["status"] == "replied"
        assert matched["indicative_price_lkr"] == 18500
    finally:
        app.dependency_overrides.clear()


def test_outcomes_summary_and_provider_failure_resilience(monkeypatch):
    client, _ = _make_client()
    try:
        # Run a feasible split request + approve it + send an enquiry
        req = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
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
        assert req.status_code == 201
        req_id = req.json()["id"]
        assert (
            client.post(
                f"/api/v1/requests/{req_id}/decision",
                headers={"Authorization": "Bearer dev:dev-buyer-1"},
                json={"decision": "approved"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/enquiries",
                headers={"Authorization": "Bearer dev:dev-buyer-1"},
                json={
                    "makerId": "maker-x",
                    "kind": "Quotation",
                    "idea": "200 plain cotton bags",
                    "requestId": req_id,
                },
            ).status_code
            == 201
        )

        outcomes = client.get("/api/v1/outcomes")
        assert outcomes.status_code == 200
        summary = outcomes.json()
        assert summary["total_requests"] == 1
        assert summary["feasible_count"] == 1
        assert summary["simulated_approved"] == 1
        assert summary["enquiries_sent"] == 1
        exposure_by_id = {m["maker_id"]: m for m in summary["maker_exposure"]}
        assert exposure_by_id["maker-x"]["assigned_plans"] == 1
        assert exposure_by_id["maker-x"]["enquiries_received"] == 1
        assert exposure_by_id["textile-linen"]["assigned_plans"] == 1

        # Simulate external model provider failure: manual browsing & direct enquiries stay up
        def broken_interpret(*args, **kwargs):
            from fastapi import HTTPException

            raise HTTPException(503, "Provider unavailable")

        monkeypatch.setattr("project.api.agent_runner.interpret", broken_interpret)
        monkeypatch.setattr("project.discovery.model_adapter.interpret", broken_interpret)
        failed_req = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={"brief": {"idea": "Wooden shelf"}},
        )
        assert failed_req.status_code == 503
        assert client.get("/api/v1/makers").status_code == 200
        direct_enq = client.post(
            "/api/v1/enquiries",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={"makerId": "wood", "kind": "Information", "idea": "Manual shelf enquiry"},
        )
        assert direct_enq.status_code == 201
    finally:
        app.dependency_overrides.clear()


def test_bounded_single_retry_and_evidence_sanitization(monkeypatch):
    from project.api.agent_runner import run_request_pipeline
    from project.api.store import MemoryStore
    from project.contracts.models import Assessment, Assignment, Brief, Candidate, DiscoveryResult

    store = MemoryStore()
    makers = store.list_makers()
    discover_calls: list[str | None] = []

    def stub_discover(brief, catalogue, feedback=None):
        discover_calls.append(feedback)
        if feedback is None:
            return DiscoveryResult(
                questions=[],
                candidates=[
                    Candidate(
                        maker_id="maker-x",
                        evidence_ids=["sample-x", "hallucinated-work-id"],
                        reason="Cotton tote batch",
                        missing=[],
                    )
                ],
            )
        return DiscoveryResult(
            questions=[],
            candidates=[
                Candidate(
                    maker_id="maker-x",
                    evidence_ids=["sample-x"],
                    reason="Cotton tote batch",
                    missing=[],
                ),
                Candidate(
                    maker_id="maker-y",
                    evidence_ids=["sample-y"],
                    reason="Overflow cotton bag batch",
                    missing=[],
                ),
            ],
        )

    def stub_assess(brief, candidates, catalogue):
        if len(candidates) == 1:
            return Assessment(
                status="infeasible",
                plan_type=None,
                assignments=[],
                indicative_total_lkr=None,
                reasons=["80-unit shortfall on maker-x"],
                gaps=[],
            )
        return Assessment(
            status="feasible",
            plan_type="split",
            assignments=[
                Assignment(maker_id="maker-x", quantity=120),
                Assignment(maker_id="maker-y", quantity=80),
            ],
            indicative_total_lkr=134000,
            reasons=["Split fits 14 days."],
            gaps=[],
        )

    monkeypatch.setattr("project.api.agent_runner._load_discover", lambda: stub_discover)
    monkeypatch.setattr("project.api.agent_runner._load_assess", lambda: stub_assess)

    result, trace = run_request_pipeline(
        Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14, divisible=True),
        makers,
    )
    assert discover_calls == [None, "80-unit shortfall on maker-x"]
    assert result.assessment is not None
    assert result.assessment.status == "feasible"
    assert result.candidates[0].evidence_ids == ["sample-x"]
    assert any("Filtered unverified evidence IDs" in line for line in trace)
    assert any("Bounded revision requested" in line for line in trace)


def test_optional_material_unit_and_collaboration_budget():
    client, _ = _make_client()
    try:
        # Optional material field alone ("cotton") matches sewing makers even if idea omits "cotton"
        res = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "brief": {
                    "idea": "200 plain bags",
                    "quantity": 200,
                    "unit": "bag",
                    "material": "cotton",
                    "deadline_days": 14,
                    "budget_lkr": 140000,
                    "divisible": True,
                }
            },
        )
        assert res.status_code == 201
        assessment = res.json()["result"]["assessment"]
        assert assessment["status"] == "feasible"
        assert assessment["plan_type"] == "split"

        # Incompatible optional material ("leather") yields no matching candidates / needs confirmation
        mismatch = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "brief": {
                    "idea": "200 tote bags",
                    "quantity": 200,
                    "unit": "bag",
                    "material": "leather",
                    "deadline_days": 14,
                    "divisible": True,
                }
            },
        )
        assert mismatch.status_code == 201
        assert mismatch.json()["result"]["candidates"] == []

        # Over-budget collaboration marks infeasible
        over_budget = client.post(
            "/api/v1/requests",
            headers={"Authorization": "Bearer dev:dev-buyer-1"},
            json={
                "brief": {
                    "idea": "Painted wooden display for cafe wall",
                    "budget_lkr": 2000,
                    "deadline_days": 14,
                }
            },
        )
        assert over_budget.status_code == 201
        assert over_budget.json()["result"]["assessment"]["status"] == "infeasible"
    finally:
        app.dependency_overrides.clear()


def test_split_picks_valid_same_skill_pair_and_respects_divisible_flag():
    from project.api.agent_runner import _fallback_assess
    from project.contracts.models import Brief, Candidate, Maker

    brief_divisible = Brief(
        idea="200 cotton bags",
        quantity=200,
        unit="bag",
        material="cotton",
        deadline_days=14,
        budget_lkr=150000,
        divisible=True,
    )
    catalogue = [
        Maker(
            maker_id="m1", skill="sewing", material="cotton", evidence_id="w1",
            sample="Bags", available_units=50, unit="bag", lead_days=10, unit_price_lkr=600,
        ),
        Maker(
            maker_id="m2", skill="sewing", material="cotton", evidence_id="w2",
            sample="Bags", available_units=60, unit="bag", lead_days=10, unit_price_lkr=650,
        ),
        Maker(
            maker_id="m3", skill="sewing", material="cotton", evidence_id="w3",
            sample="Bags", available_units=150, unit="bag", lead_days=12, unit_price_lkr=700,
        ),
        Maker(
            maker_id="wood1", skill="woodwork", material="cotton", evidence_id="w4",
            sample="Wood", available_units=150, unit="bag", lead_days=5, unit_price_lkr=500,
        ),
    ]
    candidates = [
        Candidate(maker_id="m1", evidence_ids=["w1"], reason="Sewing", missing=[]),
        Candidate(maker_id="m2", evidence_ids=["w2"], reason="Sewing", missing=[]),
        Candidate(maker_id="m3", evidence_ids=["w3"], reason="Sewing", missing=[]),
    ]
    # (m1, m2) = 110 < 200; (m1, m3) = 50 + 150 = 200 @ 50*600 + 150*700 = 135,000
    res = _fallback_assess(brief_divisible, candidates, catalogue)
    assert res.status == "feasible"
    assert res.plan_type == "split"
    assert {a.maker_id: a.quantity for a in res.assignments} == {"m1": 50, "m3": 150}
    assert res.indicative_total_lkr == 135000

    # When divisible=False, cannot split across two workshops
    res_indivisible = _fallback_assess(
        brief_divisible.model_copy(update={"divisible": False}),
        candidates,
        catalogue,
    )
    assert res_indivisible.status == "infeasible"

    # Never split across two different skills (sewing + woodwork)
    cross_skill = _fallback_assess(
        brief_divisible,
        [
            Candidate(maker_id="m1", evidence_ids=["w1"], reason="Sewing", missing=[]),
            Candidate(maker_id="wood1", evidence_ids=["w4"], reason="Wood", missing=[]),
        ],
        catalogue,
    )
    assert cross_skill.status == "infeasible"


def test_public_discovery_plan_works_for_any_user_without_mutating_buyer_requests():
    client, _ = _make_client()
    try:
        # Unauthenticated or maker user gets full split/infeasible assessment from /discovery/plan
        for headers in ({}, {"Authorization": "Bearer dev:dev-maker-wood"}):
            res = client.post(
                "/api/v1/discovery/plan",
                headers=headers,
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
            assert res.status_code == 200
            data = res.json()
            assert data["result"]["assessment"]["status"] == "feasible"
            assert data["result"]["assessment"]["plan_type"] == "split"
            assert {a["maker_id"]: a["quantity"] for a in data["result"]["assessment"]["assignments"]} == {
                "maker-x": 120,
                "textile-linen": 80,
            }

        # Outcomes summary remains untouched (stateless preview created 0 persisted requests)
        assert client.get("/api/v1/outcomes").json()["total_requests"] == 0
    finally:
        app.dependency_overrides.clear()
