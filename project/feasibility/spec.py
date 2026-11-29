"""Phase 0-2 feasibility contract specifications for split, collaboration, and unknown cases.

Each FeasibilityCase specifies exact Brief, Candidate, and Maker inputs alongside
the expected Assessment contract outcome (status, plan_type, assignments,
indicative_total_lkr, and required gaps/reasons).
"""
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field

from project.contracts.models import Brief, Candidate, IndexedTag, Maker, OfferingSpec, SamplePlan

EXAMPLE_PATH = Path(__file__).resolve().parent.parent / "contracts" / "example.json"


class ExpectedAssignment(BaseModel):
    maker_id: str
    quantity: int | None = None


class FeasibilityCase(BaseModel):
    case_id: str
    category: Literal["single", "split", "collaboration", "infeasible", "unknown"]
    description: str
    brief: Brief
    catalogue: list[Maker]
    candidates: list[Candidate]
    expected_status: Literal["feasible", "infeasible", "needs_confirmation"]
    expected_plan_type: Literal["single", "split", "collaboration"] | None
    expected_assignments: list[ExpectedAssignment] = Field(default_factory=list)
    expected_total_lkr: int | None = None
    requires_nonempty_gaps: bool = False
    requires_nonempty_reasons: bool = True
    offerings: list[OfferingSpec] = Field(default_factory=list)
    indexed_tags: list[IndexedTag] = Field(default_factory=list)
    work_kinds: dict[str, str] = Field(default_factory=dict)


def _base_textile_makers() -> list[Maker]:
    return [
        Maker(
            maker_id="maker-x",
            skill="sewing",
            material="cotton",
            evidence_id="sample-x",
            sample="Cotton tote batch",
            available_units=120,
            unit="bag",
            lead_days=12,
            unit_price_lkr=650,
        ),
        Maker(
            maker_id="maker-y",
            skill="sewing",
            material="cotton",
            evidence_id="sample-y",
            sample="Plain cotton shopping bags",
            available_units=80,
            unit="bag",
            lead_days=14,
            unit_price_lkr=700,
        ),
    ]


def _base_cafe_makers() -> list[Maker]:
    return [
        Maker(
            maker_id="wood",
            skill="Woodwork",
            material="wood",
            evidence_id="shelf",
            sample="Café wall shelving",
            available_units=8,
            unit="piece",
            lead_days=10,
            unit_price_lkr=15000,
        ),
        Maker(
            maker_id="paint",
            skill="Painting",
            material="acrylic",
            evidence_id="mural",
            sample="Botanical wall mural",
            available_units=5,
            unit="piece",
            lead_days=7,
            unit_price_lkr=14000,
        ),
    ]


def build_phase1_spec_cases() -> list[FeasibilityCase]:
    """Return canonical expected-outcome cases reviewed against example.json and models.py."""
    sample = SamplePlan.model_validate_json(EXAMPLE_PATH.read_bytes())
    textile_catalogue = _base_textile_makers()
    textile_candidates = [
        Candidate(maker_id="maker-x", evidence_ids=["sample-x"], reason="Cotton tote batch", missing=[]),
        Candidate(maker_id="maker-y", evidence_ids=["sample-y"], reason="Cotton bag sample", missing=[]),
    ]
    cafe_catalogue = _base_cafe_makers()
    cafe_candidates = [
        Candidate(maker_id="wood", evidence_ids=["shelf"], reason="Woodworking: Café wall shelving", missing=[]),
        Candidate(maker_id="paint", evidence_ids=["mural"], reason="Painting: Botanical wall mural", missing=[]),
    ]

    return [
        FeasibilityCase(
            case_id="split-200-bags-example",
            category="split",
            description="Shared fixture: 200 divisible cotton bags split 120 + 80 within 14 days.",
            brief=sample.brief,
            catalogue=sample.catalogue,
            candidates=sample.candidates,
            expected_status="feasible",
            expected_plan_type="split",
            expected_assignments=[
                ExpectedAssignment(maker_id="maker-x", quantity=120),
                ExpectedAssignment(maker_id="maker-y", quantity=80),
            ],
            expected_total_lkr=134000,
        ),
        FeasibilityCase(
            case_id="single-100-bags",
            category="single",
            description="100 cotton bags fulfilled by maker-x alone at lowest unit price.",
            brief=Brief(
                idea="100 plain cotton bags",
                quantity=100,
                unit="bag",
                material="cotton",
                deadline_days=14,
                budget_lkr=100000,
                divisible=True,
            ),
            catalogue=textile_catalogue,
            candidates=textile_candidates,
            expected_status="feasible",
            expected_plan_type="single",
            expected_assignments=[ExpectedAssignment(maker_id="maker-x", quantity=100)],
            expected_total_lkr=65000,
        ),
        FeasibilityCase(
            case_id="collab-cafe-wall-pending",
            category="collaboration",
            description="Underspecified cafe wall collaboration stays needs_confirmation until budget/deadline given.",
            brief=Brief(idea="Painted wooden display for cafe wall"),
            catalogue=cafe_catalogue,
            candidates=cafe_candidates,
            expected_status="needs_confirmation",
            expected_plan_type="collaboration",
            expected_assignments=[
                ExpectedAssignment(maker_id="wood", quantity=1),
                ExpectedAssignment(maker_id="paint", quantity=1),
            ],
            expected_total_lkr=29000,
            requires_nonempty_gaps=True,
        ),
        FeasibilityCase(
            case_id="collab-cafe-wall-feasible",
            category="collaboration",
            description="Refined cafe wall with 35,000 LKR budget and 18-day sequential deadline is feasible.",
            brief=Brief(
                idea="Painted wooden display for cafe wall (2m x 1m)",
                budget_lkr=35000,
                deadline_days=18,
            ),
            catalogue=cafe_catalogue,
            candidates=cafe_candidates,
            expected_status="feasible",
            expected_plan_type="collaboration",
            expected_assignments=[
                ExpectedAssignment(maker_id="wood", quantity=1),
                ExpectedAssignment(maker_id="paint", quantity=1),
            ],
            expected_total_lkr=29000,
        ),
        FeasibilityCase(
            case_id="infeasible-deadline-2-days",
            category="infeasible",
            description="Impossible 2-day deadline yields infeasible with no fabricated quote.",
            brief=Brief(
                idea="200 plain cotton bags",
                quantity=200,
                unit="bag",
                material="cotton",
                deadline_days=2,
                budget_lkr=140000,
                divisible=True,
            ),
            catalogue=textile_catalogue,
            candidates=textile_candidates,
            expected_status="infeasible",
            expected_plan_type=None,
            expected_assignments=[],
            expected_total_lkr=None,
        ),
        FeasibilityCase(
            case_id="infeasible-incompatible-material",
            category="infeasible",
            description="Leather request against cotton-only workshops is infeasible.",
            brief=Brief(
                idea="50 leather tote bags",
                quantity=50,
                unit="bag",
                material="leather",
                deadline_days=14,
                divisible=True,
            ),
            catalogue=textile_catalogue,
            candidates=textile_candidates,
            expected_status="infeasible",
            expected_plan_type=None,
            expected_assignments=[],
            expected_total_lkr=None,
        ),
        FeasibilityCase(
            case_id="infeasible-indivisible-200",
            category="infeasible",
            description="200 bags with divisible=False exceeds every single workshop capacity.",
            brief=Brief(
                idea="200 plain cotton bags",
                quantity=200,
                unit="bag",
                material="cotton",
                deadline_days=14,
                budget_lkr=140000,
                divisible=False,
            ),
            catalogue=textile_catalogue,
            candidates=textile_candidates,
            expected_status="infeasible",
            expected_plan_type=None,
            expected_assignments=[],
            expected_total_lkr=None,
        ),
        FeasibilityCase(
            case_id="unknown-missing-capacity-and-price",
            category="unknown",
            description="Missing critical capacity and price yields needs_confirmation and None total.",
            brief=Brief(
                idea="40 cotton drawstring pouches",
                quantity=40,
                unit="bag",
                material="cotton",
                deadline_days=14,
            ),
            catalogue=[
                Maker(
                    maker_id="textile-unconfirmed",
                    skill="sewing",
                    material="cotton",
                    evidence_id="cotton-drawstring",
                    sample="Cotton drawstring pouches",
                    available_units=None,
                    unit="bag",
                    lead_days=None,
                    unit_price_lkr=None,
                )
            ],
            candidates=[
                Candidate(
                    maker_id="textile-unconfirmed",
                    evidence_ids=["cotton-drawstring"],
                    reason="Sewing: Cotton drawstring pouches",
                    missing=["available capacity", "indicative unit price", "lead time"],
                )
            ],
            expected_status="needs_confirmation",
            expected_plan_type=None,
            expected_assignments=[],
            expected_total_lkr=None,
            requires_nonempty_gaps=True,
        ),
    ]
