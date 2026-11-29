"""Step 14 tests: project_bookings CRUD, quote acceptance, privacy-safe calendar, and dynamic capacity math."""
from datetime import date, timedelta

from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.store import MemoryStore, get_store
from project.contracts.models import BookingSpec, Brief, Candidate, Maker, OfferingSpec
from project.feasibility import assess
from project.main import app


def _client_with_memory_store() -> tuple[TestClient, MemoryStore]:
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
    return TestClient(app), store


def test_overlapping_bookings_reduce_rate_capacity_and_shift_custom_est_range():
    ref_today = date(2026, 11, 1)
    maker = Maker(
        maker_id="sew-cal",
        skill="sewing",
        material="cotton",
        evidence_id="e1",
        sample="Cotton totes",
        available_units=None,
        unit="bag",
        lead_days=None,
        unit_price_lkr=500,
    )
    rate_off = OfferingSpec(
        offering_id="off-rate-cal",
        maker_id="sew-cal",
        title="100 bags/day steady run",
        offering_kind="rate",
        skill="sewing",
        material="cotton",
        unit="bag",
        daily_rate=100,
        available_units=None,
        booked_days=0,
        booked_units=0,
        capacity_confirmed=True,
        lead_days_min=1,
        unit_price_lkr=500,
    )
    cand = Candidate(maker_id="sew-cal", evidence_ids=["e1"], reason="sewing: Cotton totes", missing=[])

    # Active 5-day / 500-unit booking overlapping [Nov 1 .. Nov 10] leaves 5 days * 100/day = 500 open units
    active_booking = BookingSpec(
        booking_id="bk-1",
        maker_id="sew-cal",
        offering_id="off-rate-cal",
        start_date=ref_today + timedelta(days=1),
        end_date=ref_today + timedelta(days=5),
        reserved_units=500,
        status="accepted",
        notes="Confirmed school tote run",
    )
    # Non-overlapping future booking (Nov 20..25) and cancelled booking must NOT reduce Nov 1..10 capacity
    future_booking = BookingSpec(
        booking_id="bk-future",
        maker_id="sew-cal",
        offering_id="off-rate-cal",
        start_date=ref_today + timedelta(days=20),
        end_date=ref_today + timedelta(days=25),
        reserved_units=400,
        status="accepted",
    )
    cancelled_booking = BookingSpec(
        booking_id="bk-cancelled",
        maker_id="sew-cal",
        offering_id="off-rate-cal",
        start_date=ref_today,
        end_date=ref_today + timedelta(days=3),
        reserved_units=400,
        status="cancelled",
    )
    bookings = [active_booking, future_booking, cancelled_booking]

    ok_500 = assess(
        Brief(idea="500 cotton bags", quantity=500, unit="bag", material="cotton", deadline_days=10),
        [cand],
        [maker],
        offerings=[rate_off],
        bookings=bookings,
        reference_date=ref_today,
    )
    assert ok_500.status == "feasible"
    assert ok_500.assignments[0].quantity == 500

    shortfall_700 = assess(
        Brief(idea="700 cotton bags", quantity=700, unit="bag", material="cotton", deadline_days=10, divisible=False),
        [cand],
        [maker],
        offerings=[rate_off],
        bookings=bookings,
        reference_date=ref_today,
    )
    assert shortfall_700.status == "infeasible"
    assert any(e.code == "SHORTFALL" for e in shortfall_700.exclusions)
    assert "shortfall of 200 units" in shortfall_700.reasons[0]

    # custom_est offering: 3 overlapping blocked days shift 4-7d est -> 7-10d est, and subtract reserved_units
    est_maker = Maker(
        maker_id="craft-cal",
        skill="Woodwork",
        material="wood",
        evidence_id="w1",
        sample="Timber stand",
        available_units=10,
        unit="piece",
        lead_days=7,
        unit_price_lkr=3000,
    )
    est_off = OfferingSpec(
        offering_id="off-est-cal",
        maker_id="craft-cal",
        title="Bespoke timber trophy",
        offering_kind="custom_est",
        skill="Woodwork",
        material="wood",
        unit="piece",
        available_units=10,
        lead_days_min=4,
        lead_days_max=7,
        unit_price_lkr=3000,
    )
    est_cand = Candidate(maker_id="craft-cal", evidence_ids=["w1"], reason="Woodwork: Timber stand", missing=[])
    est_block = BookingSpec(
        booking_id="bk-block",
        maker_id="craft-cal",
        start_date=ref_today,
        end_date=ref_today + timedelta(days=2),
        reserved_units=4,
        status="blocked",
    )
    est_res = assess(
        Brief(idea="5 wooden stands", quantity=5, unit="piece", material="wood", deadline_days=12),
        [est_cand],
        [est_maker],
        offerings=[est_off],
        bookings=[est_block],
        reference_date=ref_today,
    )
    assert est_res.status == "feasible"
    assert est_res.is_estimated is True
    assert est_res.estimated_days_range == (7, 10)

    est_over = assess(
        Brief(idea="8 wooden stands", quantity=8, unit="piece", material="wood", deadline_days=12),
        [est_cand],
        [est_maker],
        offerings=[est_off],
        bookings=[est_block],
        reference_date=ref_today,
    )
    assert est_over.status == "infeasible"
    assert any(e.code == "SHORTFALL" for e in est_over.exclusions)


def test_api_accept_enquiry_maker_blocks_calendar_and_live_capacity_reduction():
    client, _ = _client_with_memory_store()
    buyer_headers = {"Authorization": "Bearer dev:dev-buyer-1"}
    other_buyer_headers = {"Authorization": "Bearer dev:dev-buyer-2"}
    maker_x_headers = {"Authorization": "Bearer dev:dev-maker-x"}
    today = date.today()
    start_str = today.isoformat()
    end_str = (today + timedelta(days=12)).isoformat()

    try:
        # 1. Maker-x adds a clean 100 bags/day offering (available_units=None)
        off_res = client.post(
            "/api/v1/makers/me/offerings",
            headers=maker_x_headers,
            json={
                "title": "High-throughput cotton bag run",
                "offering_kind": "rate",
                "skill": "sewing",
                "material": "cotton",
                "unit": "bag",
                "daily_rate": 100,
                "lead_days_min": 1,
                "unit_price_lkr": 600,
            },
        )
        assert off_res.status_code == 201
        offering_id = off_res.json()["offering_id"]

        # Before booking: 500 bags in 15 days is feasible via maker-x (15d * 100/day = 1500 capacity)
        before_req = client.post(
            "/api/v1/requests",
            headers=buyer_headers,
            json={
                "brief": {
                    "idea": "500 plain cotton bags",
                    "quantity": 500,
                    "unit": "bag",
                    "material": "cotton",
                    "deadline_days": 15,
                    "divisible": False,
                }
            },
        )
        assert before_req.status_code == 201
        assert before_req.json()["result"]["assessment"]["status"] == "feasible"
        assert before_req.json()["result"]["assessment"]["assignments"][0]["maker_id"] == "maker-x"

        # 2. Buyer sends quotation enquiry -> cannot accept before reply -> maker replies
        enq_res = client.post(
            "/api/v1/enquiries",
            headers=buyer_headers,
            json={
                "makerId": "maker-x",
                "kind": "Quotation",
                "idea": "1300 plain cotton bags in 15 days",
            },
        )
        assert enq_res.status_code == 201
        enq_id = enq_res.json()["id"]

        early_accept = client.post(
            f"/api/v1/enquiries/{enq_id}/accept",
            headers=buyer_headers,
            json={"start_date": start_str, "end_date": end_str, "reserved_units": 1300},
        )
        assert early_accept.status_code == 409

        reply_res = client.post(
            f"/api/v1/enquiries/{enq_id}/reply",
            headers=maker_x_headers,
            json={
                "reply_text": "Confirmed slot for 1300 cotton bags.",
                "indicative_price_lkr": 780000,
                "timing": "13 days",
                "terms": "50% deposit",
            },
        )
        assert reply_res.status_code == 200

        # Cross-buyer cannot accept another buyer's enquiry
        cross_accept = client.post(
            f"/api/v1/enquiries/{enq_id}/accept",
            headers=other_buyer_headers,
            json={"start_date": start_str, "end_date": end_str, "reserved_units": 1300},
        )
        assert cross_accept.status_code == 403

        # 3. Buyer accepts replied quote -> creates project_booking and links on enquiry
        accept_res = client.post(
            f"/api/v1/enquiries/{enq_id}/accept",
            headers=buyer_headers,
            json={
                "start_date": start_str,
                "end_date": end_str,
                "offering_id": offering_id,
                "reserved_units": 1300,
                "notes": "Confirmed exhibition batch",
            },
        )
        assert accept_res.status_code == 201
        booking = accept_res.json()
        assert booking["status"] == "accepted"
        assert booking["reserved_units"] == 1300
        assert booking["enquiry_id"] == enq_id

        # Duplicate accept is blocked
        dup_accept = client.post(
            f"/api/v1/enquiries/{enq_id}/accept",
            headers=buyer_headers,
            json={"start_date": start_str, "end_date": end_str, "reserved_units": 1300},
        )
        assert dup_accept.status_code == 409

        # Buyer sent enquiries include booking summary
        my_enqs = client.get("/api/v1/me/enquiries", headers=buyer_headers).json()
        matched_enq = next(item for item in my_enqs if item["id"] == enq_id)
        assert matched_enq["booking"]["booking_id"] == booking["booking_id"]

        # 4. Maker can create a manual blocked date span and update/cancel it
        block_start = (today + timedelta(days=20)).isoformat()
        block_end = (today + timedelta(days=21)).isoformat()
        block_res = client.post(
            "/api/v1/makers/me/bookings",
            headers=maker_x_headers,
            json={
                "start_date": block_start,
                "end_date": block_end,
                "status": "blocked",
                "notes": "Machine servicing",
            },
        )
        assert block_res.status_code == 201
        block_id = block_res.json()["booking_id"]

        maker_bookings = client.get("/api/v1/makers/me/bookings", headers=maker_x_headers).json()
        assert len(maker_bookings) == 2

        # Public calendar exposes active slots without private buyer_uid or enquiry_id
        cal = client.get("/api/v1/makers/maker-x/calendar").json()
        assert cal["maker_id"] == "maker-x"
        assert len(cal["bookings"]) == 2
        assert {slot["label"] for slot in cal["bookings"]} == {"Booked project", "Studio blocked"}
        for slot in cal["bookings"]:
            assert "buyer_uid" not in slot
            assert "enquiry_id" not in slot
            assert "notes" not in slot

        # Maker cancels the manual block -> disappears from public calendar
        patch_block = client.patch(
            f"/api/v1/makers/me/bookings/{block_id}",
            headers=maker_x_headers,
            json={"status": "cancelled"},
        )
        assert patch_block.status_code == 200
        assert patch_block.json()["status"] == "cancelled"
        cal_after = client.get("/api/v1/makers/maker-x/calendar").json()
        assert len(cal_after["bookings"]) == 1

        # 5. Live request sees reduced open capacity on maker-x (13 of 15 days occupied -> 200 open units)
        req_res = client.post(
            "/api/v1/requests",
            headers=buyer_headers,
            json={
                "brief": {
                    "idea": "500 plain cotton bags",
                    "quantity": 500,
                    "unit": "bag",
                    "material": "cotton",
                    "deadline_days": 15,
                    "divisible": False,
                }
            },
        )
        assert req_res.status_code == 201
        assessment = req_res.json()["result"]["assessment"]
        # maker-x only has 200 open units left (and maker-y has 80, textile-linen has 90), so 500 non-divisible is infeasible
        assert assessment["status"] == "infeasible"
        assert any(e["code"] == "SHORTFALL" for e in assessment["exclusions"])
    finally:
        app.dependency_overrides.clear()
