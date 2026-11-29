"""Step 2 tests: Write-time Agent 1 indexer, quote verification, hash invalidation, offerings CRUD, and query-time index lookup."""
import io
import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.store import MemoryStore, get_store
from project.contracts.models import Brief
from project.discovery.catalogue import to_contract_makers
from project.discovery.discover_agent import discover
from project.discovery.indexer import extract_and_verify_tags, reindex_work_if_stale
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


def test_fixture_extraction_produces_literal_quotes_and_respects_substrate_boundary():
    tag = extract_and_verify_tags(
        "Painting. Hand-painted signs and wall murals.",
        {"id": "sign", "maker_id": "paint", "kind": "Product", "title": "Painted menu board", "description": "Hand lettering and a painted finish on a wooden board."},
        mode="fixture",
    )
    assert tag.maker_id == "paint"
    assert tag.item_id == "sign"
    assert "Painting" in tag.skills
    assert "Woodworking" not in tag.skills
    assert "wood" in tag.materials
    assert tag.evidence_quotes
    source_blob = "Painting. Hand-painted signs and wall murals. | Product: Painted menu board. Hand lettering and a painted finish on a wooden board."
    assert all(q in source_blob for q in tag.evidence_quotes)
    assert tag.source_hash


def test_gemini_indexer_rejects_hallucinated_quotes_and_unverified_claims():
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps({
                                "domain": "awards",
                                "skills": ["Metalwork", "Glassblowing"],
                                "materials": ["steel"],
                                "keywords": ["trophy", "welded"],
                                "evidence_quotes": [
                                    "Welded steel frame",
                                    "Master glassblowing kiln (not in source text)",
                                ],
                                "claims": [
                                    {"skill": "Metalwork", "evidence_quote": "Welded steel frame"},
                                    {"skill": "Glassblowing", "evidence_quote": "Master glassblowing kiln"},
                                ],
                            })
                        }
                    ]
                }
            }
        ]
    }

    class FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with (
        patch.dict("os.environ", {"MODEL_PROVIDER": "gemini", "MODEL_ID": "", "GEMINI_API_KEY": "test-key"}),
        patch("project.discovery.indexer.urlopen", return_value=FakeResp(json.dumps(payload).encode())),
    ):
        tag = extract_and_verify_tags(
            "Kelani Metal Studio. Welded steel mounts.",
            {"id": "t1", "maker_id": "forge", "kind": "Project", "title": "Welded steel frame trophy", "description": "Custom steel display."},
            mode="gemini",
        )

    assert tag.skills == ["Metalwork"]
    assert tag.evidence_quotes == ["Welded steel frame"]
    assert "Glassblowing" not in tag.skills


def test_source_hash_skips_unchanged_reextraction_and_invalidates_on_edit():
    calls = 0

    def fake_gen(source_text: str) -> str:
        nonlocal calls
        calls += 1
        return json.dumps({
            "domain": "woodwork",
            "skills": ["Woodworking"],
            "materials": ["wood"],
            "keywords": ["shelf"],
            "evidence_quotes": ["Oak shelf"],
        })

    work = {"id": "w1", "maker_id": "wood", "kind": "Project", "title": "Oak shelf", "description": "Carved oak joinery."}
    t1, changed1 = reindex_work_if_stale("Woodwork.", work, mode="gemini", generator=fake_gen)
    assert changed1 is True
    assert calls == 1

    t2, changed2 = reindex_work_if_stale("Woodwork.", work, existing_tag=t1, mode="gemini", generator=fake_gen)
    assert changed2 is False
    assert calls == 1
    assert t2 == t1

    edited_work = {"id": "w1", "maker_id": "wood", "kind": "Project", "title": "Acrylic engraved award", "description": "Laser-cut clear acrylic plaque."}
    t3, changed3 = reindex_work_if_stale("Custom studio.", edited_work, existing_tag=t1, mode="fixture")
    assert changed3 is True
    assert t3.source_hash != t1.source_hash
    assert "Acrylic fabrication" in t3.skills
    assert "Woodworking" not in t3.skills


def test_editing_work_and_offerings_updates_index_and_search_immediately():
    client, _ = _client_with_memory_store()
    wood_headers = {"Authorization": "Bearer dev:dev-maker-wood"}
    try:
        # Publish a new work with a unique keyword -> indexed immediately
        created_work = client.post(
            "/api/v1/makers/me/works",
            headers=wood_headers,
            json={
                "kind": "Project",
                "title": "Carved cedar pergolas",
                "description": "Custom outdoor timber pergola joinery.",
            },
        )
        assert created_work.status_code == 201
        work_id = created_work.json()["id"]

        before = client.get("/api/v1/makers", params={"q": "pergolas"}).json()
        assert any(m["id"] == "wood" and any(w["id"] == work_id for w in m["works"]) for m in before)

        # Edit the work -> engraved acrylic plaque; old tags/keywords must be invalidated cleanly
        edited = client.patch(
            f"/api/v1/makers/me/works/{work_id}",
            headers=wood_headers,
            json={
                "title": "Engraved acrylic plaque",
                "description": "Precision laser-cut clear acrylic trophy display.",
            },
        )
        assert edited.status_code == 200

        after_old = client.get("/api/v1/makers", params={"q": "pergolas"}).json()
        assert all(w["id"] != work_id for m in after_old for w in m["works"])

        after_new = client.get("/api/v1/makers", params={"q": "acrylic"}).json()
        wood_hit = next(m for m in after_new if m["id"] == "wood")
        assert any(w["id"] == work_id for w in wood_hit["works"])
        edited_tag = next(t for t in wood_hit["indexed_tags"] if t["item_id"] == work_id)
        assert "Acrylic fabrication" in edited_tag["skills"]
        assert "Woodworking" not in edited_tag["skills"]
        assert "pergolas" not in edited_tag["keywords"]

        # Create & update maker offerings
        created_off = client.post(
            "/api/v1/makers/me/offerings",
            headers=wood_headers,
            json={
                "title": "Batch laser-cut acrylic awards",
                "offering_kind": "rate",
                "skill": "Acrylic fabrication",
                "material": "acrylic",
                "unit": "piece",
                "daily_rate": 20,
                "available_units": 200,
                "lead_days_min": 3,
                "lead_days_max": 10,
                "unit_price_lkr": 3200,
            },
        )
        assert created_off.status_code == 201
        off_id = created_off.json()["offering_id"]

        patched_off = client.patch(
            f"/api/v1/makers/me/offerings/{off_id}",
            headers=wood_headers,
            json={"daily_rate": 25, "est_note": "25 awards/day"},
        )
        assert patched_off.status_code == 200
        assert patched_off.json()["daily_rate"] == 25

        listed = client.get("/api/v1/makers/me/offerings", headers=wood_headers).json()
        assert any(o["offering_id"] == off_id and o["daily_rate"] == 25 for o in listed)
    finally:
        app.dependency_overrides.clear()


def test_query_time_discovery_reads_indexed_tags_without_raw_portfolio_sources():
    recorded_sources: list[list[str]] = []
    from project.discovery import discover_agent

    real_interpret = discover_agent.interpret_brief

    def spy_interpret(query: str, sources: list[str]):
        recorded_sources.append(list(sources))
        return real_interpret(query, sources)

    with (
        patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}),
        patch("project.discovery.discover_agent.interpret_brief", side_effect=spy_interpret),
    ):
        result = discover(
            Brief(idea="I want a painted wooden display for my cafe wall"),
            to_contract_makers(),
        )

    assert recorded_sources == [[]]
    by_id = {c.maker_id: c for c in result.candidates}
    assert {"wood", "paint"}.issubset(by_id)
    assert "shelf" in by_id["wood"].evidence_ids or "rail" in by_id["wood"].evidence_ids
