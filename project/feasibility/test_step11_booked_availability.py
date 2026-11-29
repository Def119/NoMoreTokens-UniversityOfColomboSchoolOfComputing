"""Step 11 tests: Booked days/units accounting and unconfirmed rate slot confirmation."""
from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.store import MemoryStore, get_store
from project.contracts.models import Brief, Candidate, Maker, OfferingSpec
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


def test_booked_days_reduces_100_per_day_for_10_days_to_200_open_units():
    maker_booked = Maker(
        maker_id="sew-booked",
        skill="sewing",
        material="cotton",
        evidence_id="e1",
        sample="Cotton totes",
        available_units=None,
        unit="bag",
        lead_days=None,
        unit_price_lkr=500,
    )
    off_booked = OfferingSpec(
        offering_id="off-booked",
        maker_id="sew-booked",
        title="100 bags/day (8d booked)",
        offering_kind="rate",
        skill="sewing",
        material="cotton",
        unit="bag",
        daily_rate=100,
        available_units=None,
        booked_days=8,
        booked_units=0,
        capacity_confirmed=True,
        lead_days_min=1,
        unit_price_lkr=500,
    )
    cand_booked = Candidate(maker_id="sew-booked", evidence_ids=["e1"], reason="sewing: Cotton totes", missing=[])

    # 2 open days * 100/day = 200 units -> qty=200 succeeds
    ok_200 = assess(
        Brief(idea="200 cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=10),
        [cand_booked],
        [maker_booked],
        offerings=[off_booked],
    )
    assert ok_200.status == "feasible"
    assert ok_200.plan_type == "single"
    assert ok_200.assignments[0].quantity == 200

    # qty=500 non-divisible -> SHORTFALL of 300 (never 1,000 open units)
    shortfall_500 = assess(
        Brief(idea="500 cotton bags", quantity=500, unit="bag", material="cotton", deadline_days=10, divisible=False),
        [cand_booked],
        [maker_booked],
        offerings=[off_booked],
    )
    assert shortfall_500.status == "infeasible"
    assert any(e.code == "SHORTFALL" for e in shortfall_500.exclusions)
    assert "shortfall of 300 units" in shortfall_500.reasons[0]

    # qty=500 divisible with backup workshop holding 350 -> splits 200 + 300
    maker_backup = Maker(
        maker_id="sew-backup",
        skill="sewing",
        material="cotton",
        evidence_id="e2",
        sample="Cotton totes",
        available_units=350,
        unit="bag",
        lead_days=6,
        unit_price_lkr=620,
    )
    cand_backup = Candidate(maker_id="sew-backup", evidence_ids=["e2"], reason="sewing: Cotton totes", missing=[])
    split_500 = assess(
        Brief(idea="500 cotton bags", quantity=500, unit="bag", material="cotton", deadline_days=10, divisible=True),
        [cand_booked, cand_backup],
        [maker_booked, maker_backup],
        offerings=[off_booked],
    )
    assert split_500.status == "feasible"
    assert split_500.plan_type == "split"
    assert {(a.maker_id, a.quantity) for a in split_500.assignments} == {
        ("sew-booked", 200),
        ("sew-backup", 300),
    }


def test_booked_units_and_unconfirmed_pure_rate_flags_needs_confirmation():
    maker = Maker(
        maker_id="sew-tentative",
        skill="sewing",
        material="cotton",
        evidence_id="e1",
        sample="Cotton bags",
        available_units=None,
        unit="bag",
        lead_days=None,
        unit_price_lkr=550,
    )
    # 50/day * (10 - 0) - 100 booked_units = 400 open units, unconfirmed booking load
    offering = OfferingSpec(
        offering_id="off-tentative",
        maker_id="sew-tentative",
        title="50 bags/day tentative open slots",
        offering_kind="rate",
        skill="sewing",
        material="cotton",
        unit="bag",
        daily_rate=50,
        available_units=None,
        booked_days=0,
        booked_units=100,
        capacity_confirmed=False,
        lead_days_min=2,
        unit_price_lkr=550,
    )
    cand = Candidate(maker_id="sew-tentative", evidence_ids=["e1"], reason="sewing: Cotton bags", missing=[])

    # Within 400 open capacity, but capacity_confirmed=False on pure rate offering forces needs_confirmation + is_estimated=True
    uncertain = assess(
        Brief(idea="350 cotton bags", quantity=350, unit="bag", material="cotton", deadline_days=10),
        [cand],
        [maker],
        offerings=[offering],
    )
    assert uncertain.status == "needs_confirmation"
    assert uncertain.is_estimated is True
    assert any("booking confirmation" in g.lower() for g in uncertain.gaps)

    # Exceeding remaining 400 open units (450 requested) is still caught as SHORTFALL
    too_big = assess(
        Brief(idea="450 cotton bags", quantity=450, unit="bag", material="cotton", deadline_days=10),
        [cand],
        [maker],
        offerings=[offering],
    )
    assert too_big.status == "infeasible"
    assert any(e.code == "SHORTFALL" for e in too_big.exclusions)


def test_api_offerings_create_and_update_persist_booked_fields_and_drive_request():
    client, _ = _client_with_memory_store()
    maker_headers = {"Authorization": "Bearer dev:dev-maker-x"}
    buyer_headers = {"Authorization": "Bearer dev:dev-buyer-1"}
    try:
        created = client.post(
            "/api/v1/makers/me/offerings",
            headers=maker_headers,
            json={
                "title": "Rush cotton bags (booked 8d)",
                "offering_kind": "rate",
                "skill": "sewing",
                "material": "cotton",
                "unit": "bag",
                "daily_rate": 100,
                "booked_days": 8,
                "booked_units": 50,
                "capacity_confirmed": False,
                "lead_days_min": 1,
                "unit_price_lkr": 640,
            },
        )
        assert created.status_code == 201
        off = created.json()
        assert off["booked_days"] == 8
        assert off["booked_units"] == 50
        assert off["capacity_confirmed"] is False

        patched = client.patch(
            f"/api/v1/makers/me/offerings/{off['offering_id']}",
            headers=maker_headers,
            json={"booked_days": 6, "booked_units": 0, "capacity_confirmed": True},
        )
        assert patched.status_code == 200
        assert patched.json()["booked_days"] == 6
        assert patched.json()["booked_units"] == 0
        assert patched.json()["capacity_confirmed"] is True

        public_maker = client.get("/api/v1/makers/maker-x").json()
        persisted = next(o for o in public_maker["offerings"] if o["offering_id"] == off["offering_id"])
        assert persisted["booked_days"] == 6
        assert persisted["capacity_confirmed"] is True

        req = client.post(
            "/api/v1/requests",
            headers=buyer_headers,
            json={
                "brief": {
                    "idea": "200 cotton bags",
                    "quantity": 200,
                    "unit": "bag",
                    "material": "cotton",
                    "deadline_days": 10,
                    "divisible": True,
                }
            },
        )
        assert req.status_code == 201
    finally:
        app.dependency_overrides.clear()
