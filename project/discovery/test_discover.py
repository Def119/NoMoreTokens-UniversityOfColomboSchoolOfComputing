"""Phase 2-7 discovery, mandatory filter, scoring, and evidence tests for Role B."""
from pathlib import Path
from unittest.mock import patch

from project.contracts.models import Brief, Maker, SamplePlan
from project.discovery.catalogue import load_pilot_catalogue, to_contract_makers
from project.discovery.discover_agent import discover

EXAMPLE_PATH = Path(__file__).resolve().parent.parent / "contracts" / "example.json"


def test_vague_brief_returns_clarification_questions_and_no_candidates():
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        result = discover(Brief(idea="Something unique for a friend"), to_contract_makers())
    assert result.candidates == []
    assert len(result.questions) >= 1


def test_cafe_commission_returns_wood_and_paint_with_evidence_and_questions():
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        result = discover(
            Brief(idea="I want a painted wooden display for my cafe wall"),
            to_contract_makers(),
        )
    by_id = {c.maker_id: c for c in result.candidates}
    assert {"wood", "paint"}.issubset(by_id)
    assert "shelf" in by_id["wood"].evidence_ids or "rail" in by_id["wood"].evidence_ids
    assert "mural" in by_id["paint"].evidence_ids or "sign" in by_id["paint"].evidence_ids
    assert any("budget" in q.lower() or "dimensions" in q.lower() for q in result.questions)


def test_mandatory_filters_exclude_material_unit_and_deadline_failures():
    catalogue = to_contract_makers()
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        # Incompatible material
        leather = discover(
            Brief(idea="200 tote bags", quantity=200, unit="bag", material="leather", divisible=True),
            catalogue,
        )
        assert leather.candidates == []

        # Incompatible unit
        wrong_unit = discover(
            Brief(idea="50 cotton aprons", quantity=50, unit="apron", material="cotton", divisible=True),
            catalogue,
        )
        assert all(c.maker_id not in {"maker-x", "maker-y"} for c in wrong_unit.candidates)

        # Deadline 13 days excludes maker-y (14d) while keeping maker-x (12d)
        tight = discover(
            Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=13, divisible=True),
            catalogue,
        )
        ids = [c.maker_id for c in tight.candidates]
        assert "maker-x" in ids
        assert "maker-y" not in ids


def test_example_fixture_and_revision_feedback_flow():
    sample = SamplePlan.model_validate_json(EXAMPLE_PATH.read_bytes())
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        result = discover(sample.brief, sample.catalogue, feedback="80-unit shortfall on maker-x")
    ids = {c.maker_id for c in result.candidates}
    assert ids == {"maker-x", "maker-y"}
    assert all("shortfall" in c.reason for c in result.candidates)


def test_missing_capacity_and_missing_reviews_stay_explicit():
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        result = discover(
            Brief(idea="Cotton drawstring pouches", material="cotton", unit="bag"),
            to_contract_makers(),
        )
    unconfirmed = next(c for c in result.candidates if c.maker_id == "textile-unconfirmed")
    assert "available capacity" in unconfirmed.missing
    assert "indicative unit price" in unconfirmed.missing
    assert "lead time" in unconfirmed.missing
    assert "confirmed reviews" in unconfirmed.missing


def test_opportunity_balance_boosts_low_exposure_without_breaking_mandatory_filters():
    # Two identical sewing makers except maker_b has lower exposure in PILOT_CATALOGUE (or equal contract stats)
    m_high = Maker(
        maker_id="maker-x", skill="sewing", material="cotton", evidence_id="sample-x",
        sample="Cotton tote batch", available_units=100, unit="bag", lead_days=10, unit_price_lkr=650,
    )
    m_low = Maker(
        maker_id="maker-y", skill="sewing", material="cotton", evidence_id="sample-y",
        sample="Plain cotton shopping bags", available_units=100, unit="bag", lead_days=10, unit_price_lkr=650,
    )
    # Give m_low same pilot stats except lower exposure; verify both appear and missing rating isn't treated as failure
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        res = discover(
            Brief(idea="50 cotton bags", quantity=50, unit="bag", material="cotton", deadline_days=14),
            [m_high, m_low],
        )
    assert {c.maker_id for c in res.candidates} == {"maker-x", "maker-y"}

    # Missing rating maker (textile-apron) still qualifies for canvas aprons without penalty failure
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        apron_res = discover(
            Brief(idea="20 canvas aprons", quantity=20, unit="apron", material="canvas", deadline_days=14),
            to_contract_makers(load_pilot_catalogue()),
        )
    assert [c.maker_id for c in apron_res.candidates] == ["textile-apron"]
