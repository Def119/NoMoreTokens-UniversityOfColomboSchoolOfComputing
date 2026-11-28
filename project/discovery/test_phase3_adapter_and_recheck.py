"""Phase 7-11 tests for Role B provider adapter validation and split recheck."""
import io
import json
from unittest.mock import patch

from fastapi import HTTPException
import pytest

from project.contracts.models import Assignment, Brief, Candidate, Maker
from project.discovery.discover_agent import recheck_split
from project.discovery.model_adapter import interpret_brief, validate_interpretation
from project.discovery.skills import Interpretation, Tag, Task


def test_validate_interpretation_drops_bad_indices_and_hallucinated_quotes():
    sources = ["Woodwork. Oak display rail.", "Painting. Botanical mural."]
    raw = Interpretation(
        tasks=[Task(skill="Woodwork", task="Make rail")],
        tags=[
            Tag(source=0, skill="Woodwork", quote="Oak display rail"),
            Tag(source=5, skill="Woodwork", quote="Out of range"),
            Tag(source=1, skill="Woodwork", quote="Fabricated quote not in source"),
            Tag(source=1, skill="UnknownSkill", quote="Botanical mural"),
        ],
        question="  What size?  ",
    )
    cleaned = validate_interpretation(raw, sources)
    assert len(cleaned.tags) == 1
    assert cleaned.tags[0].source == 0
    assert cleaned.tags[0].quote == "Oak display rail"
    assert cleaned.question == "What size?"


def test_interpret_brief_gemini_adapter_validates_mocked_response():
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps({
                                "tasks": [{"skill": "Woodwork", "task": "Build wooden display"}],
                                "tags": [{"source": 0, "skill": "Woodwork", "quote": "Timber displays"}],
                                "question": None,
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
        patch("project.discovery.skills.urlopen", return_value=FakeResp(json.dumps(payload).encode())),
    ):
        interp, mode = interpret_brief("wooden display", ["Woodwork. Timber displays"])
    assert mode == "gemini"
    assert interp.tasks[0].skill == "Woodwork"
    assert interp.tags[0].quote == "Timber displays"
    assert interp.question == ""


def test_interpret_brief_raises_503_when_gemini_key_missing():
    with patch.dict("os.environ", {"MODEL_PROVIDER": "gemini", "GEMINI_API_KEY": ""}, clear=False):
        with pytest.raises(HTTPException) as exc:
            interpret_brief("wooden display", ["Woodwork. Timber displays"])
    assert exc.value.status_code == 503


def test_recheck_split_approves_compatible_within_budget():
    brief = Brief(
        idea="200 plain cotton bags",
        quantity=200,
        unit="bag",
        material="cotton",
        deadline_days=14,
        budget_lkr=140000,
        divisible=True,
    )
    catalogue = [
        Maker(
            maker_id="maker-x", skill="sewing", material="cotton", evidence_id="sample-x",
            sample="Cotton tote bag", available_units=120, unit="bag", lead_days=12, unit_price_lkr=650,
        ),
        Maker(
            maker_id="maker-y", skill="sewing", material="cotton", evidence_id="sample-y",
            sample="Plain cotton shopping bags", available_units=80, unit="bag", lead_days=14, unit_price_lkr=700,
        ),
    ]
    candidates = [
        Candidate(maker_id="maker-x", evidence_ids=["sample-x"], reason="Cotton tote", missing=[]),
        Candidate(maker_id="maker-y", evidence_ids=["sample-y"], reason="Cotton bags", missing=[]),
    ]
    assignments = [
        Assignment(maker_id="maker-x", quantity=120),
        Assignment(maker_id="maker-y", quantity=80),
    ]
    result = recheck_split(brief, assignments, catalogue, candidates)
    assert result.approved is True
    assert result.combined_cost_lkr == 134000


def test_recheck_split_rejects_over_budget_or_material_mismatch():
    brief = Brief(
        idea="200 plain cotton bags",
        quantity=200,
        unit="bag",
        material="cotton",
        deadline_days=14,
        budget_lkr=130000,
        divisible=True,
    )
    catalogue = [
        Maker(
            maker_id="maker-x", skill="sewing", material="cotton", evidence_id="sample-x",
            sample="Cotton tote bag", available_units=120, unit="bag", lead_days=12, unit_price_lkr=650,
        ),
        Maker(
            maker_id="maker-y", skill="sewing", material="cotton", evidence_id="sample-y",
            sample="Plain cotton shopping bags", available_units=80, unit="bag", lead_days=14, unit_price_lkr=700,
        ),
        Maker(
            maker_id="maker-z", skill="sewing", material="canvas", evidence_id="sample-z",
            sample="Canvas bags", available_units=80, unit="bag", lead_days=10, unit_price_lkr=500,
        ),
    ]
    candidates = [
        Candidate(maker_id="maker-x", evidence_ids=["sample-x"], reason="Cotton tote", missing=[]),
        Candidate(maker_id="maker-y", evidence_ids=["sample-y"], reason="Cotton bags", missing=[]),
        Candidate(maker_id="maker-z", evidence_ids=["sample-z"], reason="Canvas bags", missing=[]),
    ]

    over_budget = recheck_split(
        brief,
        [Assignment(maker_id="maker-x", quantity=120), Assignment(maker_id="maker-y", quantity=80)],
        catalogue,
        candidates,
    )
    assert over_budget.approved is False
    assert over_budget.combined_cost_lkr == 134000

    mismatch = recheck_split(
        brief.model_copy(update={"budget_lkr": 200000}),
        [Assignment(maker_id="maker-x", quantity=120), Assignment(maker_id="maker-z", quantity=80)],
        catalogue,
        candidates,
    )
    assert mismatch.approved is False
    assert "material mismatch" in mismatch.reasons[0].lower()
