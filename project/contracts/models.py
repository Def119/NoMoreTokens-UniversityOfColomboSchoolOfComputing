"""Shared domain types. Missing measurements are represented by None."""
from datetime import date, datetime
from typing import Any, Literal, Protocol
from pydantic import BaseModel, Field, model_validator


BookingStatus = Literal["accepted", "in_progress", "completed", "cancelled", "blocked"]


class BookingSpec(BaseModel):
    """A date-range reservation or manual studio block for a workshop."""

    booking_id: str
    maker_id: str
    offering_id: str | None = None
    request_id: str | None = None
    enquiry_id: str | None = None
    buyer_uid: str | None = None
    start_date: date
    end_date: date
    reserved_units: int = Field(default=0, ge=0)
    status: BookingStatus = "accepted"
    notes: str = ""
    created_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> "BookingSpec":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class BookingCreate(BaseModel):
    """Payload for a maker creating a manual block or booking."""

    offering_id: str | None = None
    start_date: date
    end_date: date
    reserved_units: int = Field(default=0, ge=0)
    status: Literal["accepted", "in_progress", "blocked"] = "blocked"
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _validate_dates(self) -> "BookingCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class OfferingSpec(BaseModel):
    """A maker's service offering modeled as fixed daily rate or custom est."""

    offering_id: str
    maker_id: str
    title: str
    offering_kind: Literal["rate", "custom_est"]
    skill: str
    material: str | None = None
    unit: str
    daily_rate: int | None = Field(default=None, gt=0)
    available_units: int | None = Field(default=None, ge=0)
    booked_days: int = Field(default=0, ge=0)
    booked_units: int = Field(default=0, ge=0)
    capacity_confirmed: bool = True
    lead_days_min: int | None = Field(default=None, ge=0)
    lead_days_max: int | None = Field(default=None, ge=0)
    unit_price_lkr: int | None = Field(default=None, ge=0)
    est_note: str | None = None


class IndexedTag(BaseModel):
    """Normalized skill/material/keyword index record for one portfolio item."""

    maker_id: str
    item_id: str
    domain: str = "general"
    skills: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    evidence_quotes: list[str] = Field(default_factory=list)
    source_hash: str = ""


class PathwaySpec(BaseModel):
    """One decomposed material/process pathway and its covered vs. uncovered skills."""

    pathway_id: str
    label: str
    material: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    covered_skills: list[str] = Field(default_factory=list)
    uncovered_skills: list[str] = Field(default_factory=list)
    coverage_ratio: float = Field(default=1.0, ge=0.0, le=1.0)
    candidate_ids: list[str] = Field(default_factory=list)
    substitutions: list[str] = Field(default_factory=list)
    requires_buyer_approval: bool = False


class RejectionReason(BaseModel):
    """Explicit constraint failure code explaining why a candidate was excluded."""

    maker_id: str
    code: str
    reason: str


class Brief(BaseModel):
    idea: str
    quantity: int | None = Field(default=None, gt=0)
    unit: str | None = None
    material: str | None = None
    deadline_days: int | None = Field(default=None, ge=0)
    budget_lkr: int | None = Field(default=None, ge=0)
    divisible: bool = False
    parallel_stages: bool = False
    strict_material: bool = True


class Maker(BaseModel):
    maker_id: str
    skill: str
    material: str | None
    evidence_id: str
    sample: str
    available_units: int | None = Field(ge=0)
    unit: str
    lead_days: int | None = Field(ge=0)
    unit_price_lkr: int | None = Field(ge=0)


class Candidate(BaseModel):
    maker_id: str
    evidence_ids: list[str]
    reason: str
    missing: list[str]
    score_breakdown: dict[str, float] | None = None
    history_alignment_score: float | None = None
    matched_project_count: int = 0
    matched_evidence_titles: list[str] = Field(default_factory=list)
    pathway_id: str | None = None


class DiscoveryResult(BaseModel):
    questions: list[str]
    candidates: list[Candidate]
    pathways: list[PathwaySpec] = Field(default_factory=list)
    decomposed_skills: list[str] = Field(default_factory=list)
    uncovered_tasks: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)


class Assignment(BaseModel):
    maker_id: str
    quantity: int | None = Field(default=None, gt=0)
    task: str | None = None


class Assessment(BaseModel):
    status: Literal["feasible", "infeasible", "needs_confirmation"]
    plan_type: Literal["single", "split", "collaboration"] | None
    assignments: list[Assignment]
    indicative_total_lkr: int | None = Field(ge=0)
    reasons: list[str]
    gaps: list[str]
    is_estimated: bool = False
    estimated_days_range: tuple[int, int] | None = None
    selectable_options: list[dict[str, Any]] = Field(default_factory=list)
    uncovered_tasks: list[str] = Field(default_factory=list)
    exclusions: list[RejectionReason] = Field(default_factory=list)
    selected_pathway_id: str | None = None
    substitutions: list[str] = Field(default_factory=list)
    requires_buyer_approval: bool = False


class SamplePlan(BaseModel):
    synthetic: Literal[True]
    brief: Brief
    catalogue: list[Maker]
    candidates: list[Candidate]
    assessment: Assessment
    trace: list[str]


class Discover(Protocol):
    def __call__(self, brief: Brief, catalogue: list[Maker],
                 feedback: str | None = None) -> DiscoveryResult: ...


class Assess(Protocol):
    def __call__(self, brief: Brief, candidates: list[Candidate],
                 catalogue: list[Maker]) -> Assessment: ...
