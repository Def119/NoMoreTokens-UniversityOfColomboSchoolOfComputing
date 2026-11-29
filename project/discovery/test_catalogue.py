"""Phase 0-2 contract, catalogue, and model-access tests for Role B."""
from pathlib import Path
from unittest.mock import patch

from project.contracts.models import Candidate, DiscoveryResult, Maker, SamplePlan
from project.discovery.catalogue import (
    PILOT_CATALOGUE,
    index_tags,
    load_pilot_catalogue,
    to_contract_makers,
)
from project.discovery.model_adapter import check_model_access

EXAMPLE_PATH = Path(__file__).resolve().parent.parent / "contracts" / "example.json"


def test_shared_example_fixture_contract_and_textile_ids():
    sample = SamplePlan.model_validate_json(EXAMPLE_PATH.read_bytes())
    assert sample.synthetic is True
    assert sample.brief.quantity == 200
    assert sample.brief.divisible is True

    catalogue_by_id = {m.maker_id: m for m in load_pilot_catalogue()}
    for fx_maker in sample.catalogue:
        assert fx_maker.maker_id in catalogue_by_id
        seed_maker = catalogue_by_id[fx_maker.maker_id]
        work_ids = {w.id for w in seed_maker.works}
        assert fx_maker.evidence_id in work_ids
        assert seed_maker.available_units == fx_maker.available_units
        assert seed_maker.unit_price_lkr == fx_maker.unit_price_lkr
        assert seed_maker.lead_days == fx_maker.lead_days


def test_pilot_catalogue_has_stable_unique_ids_and_honest_unknowns():
    entries = load_pilot_catalogue()
    assert 12 <= len(entries) <= 15

    maker_ids = [e.maker_id for e in entries]
    assert len(maker_ids) == len(set(maker_ids))

    work_ids = [w.id for e in entries for w in e.works]
    assert len(work_ids) == len(set(work_ids))

    # Cafe commission makers exist
    assert {"wood", "paint", "forge", "cast"}.issubset(set(maker_ids))
    # Textile makers exist, including one with missing capacity/price kept as None
    assert {"maker-x", "maker-y", "textile-apron", "textile-unconfirmed"}.issubset(set(maker_ids))

    unconfirmed = next(e for e in entries if e.maker_id == "textile-unconfirmed")
    assert unconfirmed.available_units is None
    assert unconfirmed.unit_price_lkr is None
    assert unconfirmed.lead_days is None
    assert unconfirmed.rating is None

    contract_makers = to_contract_makers(entries)
    assert all(isinstance(m, Maker) for m in contract_makers)

    # Candidate & DiscoveryResult contract smoke check
    discovery = DiscoveryResult(
        questions=[],
        candidates=[
            Candidate(
                maker_id="wood",
                evidence_ids=["shelf"],
                reason="Café wall shelving",
                missing=[],
            )
        ],
    )
    assert discovery.candidates[0].evidence_ids == ["shelf"]


def test_catalogue_skill_tag_indexing():
    tags = index_tags(PILOT_CATALOGUE)
    assert "Woodworking" in tags["wood"]["shelf"]
    assert "Painting" in tags["paint"]["mural"]
    assert "Sewing" in tags["maker-x"]["sample-x"]
    assert "Sewing" in tags["maker-y"]["sample-y"]
    assert "Resin casting" in tags["cast"]["inlay"]


def test_model_access_fixture_mode_works_offline():
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture", "GEMINI_API_KEY": ""}, clear=False):
        status = check_model_access(probe_live=False)
        assert status.provider == "fixture"
        assert status.api_key_present is False


def test_interpretation_accepts_null_question_from_model():
    from project.discovery.skills import Interpretation

    parsed = Interpretation.model_validate_json('{"tasks": [], "tags": [], "question": null}')
    assert parsed.question == ""
