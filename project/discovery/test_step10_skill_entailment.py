"""Step 10 tests: Semantic skill-action entailment guard beyond literal substring quotes."""
import io
import json
from unittest.mock import patch

from project.discovery.indexer import extract_and_verify_tags, verify_skill_entailment
from project.discovery.model_adapter import interpret_brief, validate_interpretation
from project.discovery.skills import Interpretation, Tag, Task


def test_verify_skill_entailment_blocks_passive_substrate_and_finishing_traps():
    # Painting a wooden cabinet or wooden board is Painting, never Woodworking
    assert verify_skill_entailment("Woodworking", "Painted a wooden cabinet") is False
    assert verify_skill_entailment("Woodwork", "Painted menu board on a wooden board") is False
    assert verify_skill_entailment("Woodworking", "Hand-painted wooden keepsake box") is False
    assert verify_skill_entailment("Painting", "Painted a wooden cabinet") is True
    assert verify_skill_entailment("Painting", "Painted menu board on a wooden board") is True

    # Painting metal or painting with acrylic paint does not prove Metalwork or Acrylic fabrication
    assert verify_skill_entailment("Metalwork", "Painted a steel sign") is False
    assert verify_skill_entailment("Painting", "Painted a steel sign") is True
    assert verify_skill_entailment("Acrylic fabrication", "Painted with acrylic paint on wood") is False
    assert verify_skill_entailment("Painting", "Painted with acrylic paint on wood") is True

    # Clipped quote inside a painted context clause is also caught via context_text
    assert (
        verify_skill_entailment(
            "Woodworking",
            "wooden cabinet",
            context_text="Studio. | Product: Painted a wooden cabinet.",
        )
        is False
    )

    # Genuine woodworking, metalwork, and laser-cut acrylic pass
    assert verify_skill_entailment("Woodworking", "Oak display rail") is True
    assert verify_skill_entailment("Woodwork", "Carved oak joinery") is True
    assert verify_skill_entailment("Metalwork", "Welded steel display frame") is True
    assert verify_skill_entailment("Acrylic fabrication", "Laser-cut clear acrylic trophy") is True


def test_gemini_indexer_strips_hallucinated_woodworking_from_literal_painted_quote():
    work = {
        "id": "cab-1",
        "maker_id": "paint",
        "kind": "Project",
        "title": "Cabinet finish",
        "description": "Painted a wooden cabinet.",
    }
    source_bio = "Brush House. Hand lettering and murals."

    # Adversarial claims: Gemini quotes "Painted a wooden cabinet" verbatim for both Painting and Woodworking
    claims_payload = json.dumps(
        {
            "domain": "cafe_decor",
            "skills": ["Woodworking", "Painting"],
            "materials": ["wood"],
            "keywords": ["painted", "cabinet"],
            "evidence_quotes": ["Painted a wooden cabinet"],
            "claims": [
                {"skill": "Woodworking", "evidence_quote": "Painted a wooden cabinet"},
                {"skill": "Painting", "evidence_quote": "Painted a wooden cabinet"},
            ],
        }
    )
    tag = extract_and_verify_tags(
        source_bio,
        work,
        mode="gemini",
        generator=lambda _: claims_payload,
    )
    assert tag.skills == ["Painting"]
    assert "Woodworking" not in tag.skills
    assert "Painted a wooden cabinet" in tag.evidence_quotes

    # Adversarial fallback when Gemini omits `claims` and uses top-level `skills` + `evidence_quotes`
    fallback_payload = json.dumps(
        {
            "domain": "cafe_decor",
            "skills": ["Woodworking", "Painting"],
            "materials": ["wood"],
            "keywords": ["cabinet"],
            "evidence_quotes": ["Painted a wooden cabinet"],
        }
    )
    tag2 = extract_and_verify_tags(
        source_bio,
        work,
        mode="gemini",
        generator=lambda _: fallback_payload,
    )
    assert tag2.skills == ["Painting"]
    assert "Woodworking" not in tag2.skills


def test_gemini_interpret_brief_validate_interpretation_rejects_wrong_craft_literal_quote():
    sources = [
        "Brush House. Hand-painted signs. | Painted a wooden cabinet.",
        "Kotte Wood Studio. | Carved oak joinery and fitted timber shelving.",
    ]
    raw = Interpretation(
        tasks=[
            Task(skill="Woodworking", task="Build wooden cabinet"),
            Task(skill="Painting", task="Paint wooden surface"),
        ],
        tags=[
            Tag(source=0, skill="Woodworking", quote="Painted a wooden cabinet"),
            Tag(source=0, skill="Painting", quote="Painted a wooden cabinet"),
            Tag(source=1, skill="Woodworking", quote="Carved oak joinery"),
        ],
        question="",
    )
    cleaned = validate_interpretation(raw, sources)
    assert [(t.source, t.skill, t.quote) for t in cleaned.tags] == [
        (0, "Painting", "Painted a wooden cabinet"),
        (1, "Woodworking", "Carved oak joinery"),
    ]

    # Full mocked Gemini HTTP response path through interpret_brief
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    "tasks": [
                                        {"skill": "Woodworking", "task": "Build wooden cabinet"},
                                        {"skill": "Painting", "task": "Paint cabinet"},
                                    ],
                                    "tags": [
                                        {"source": 0, "skill": "Woodworking", "quote": "Painted a wooden cabinet"},
                                        {"source": 0, "skill": "Painting", "quote": "Painted a wooden cabinet"},
                                    ],
                                    "question": None,
                                }
                            )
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
        interp, mode = interpret_brief(
            "Build and paint a wooden cabinet",
            ["Brush House. | Painted a wooden cabinet."],
        )
    assert mode == "gemini"
    assert [(t.source, t.skill) for t in interp.tags] == [(0, "Painting")]
