"""Shared domain types. Missing measurements are represented by None."""
from typing import Literal, Protocol
from pydantic import BaseModel, Field


class Brief(BaseModel):
    idea: str
    quantity: int | None = Field(default=None, gt=0)
    unit: str | None = None
    material: str | None = None
    deadline_days: int | None = Field(default=None, ge=0)
    budget_lkr: int | None = Field(default=None, ge=0)
    divisible: bool = False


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


class DiscoveryResult(BaseModel):
    questions: list[str]
    candidates: list[Candidate]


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
