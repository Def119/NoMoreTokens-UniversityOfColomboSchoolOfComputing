"""HTTP API schemas for Role A routes."""
from datetime import date, datetime
from typing import Any, Literal
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator

from project.contracts.models import (
    Assessment,
    BookingCreate,
    BookingSpec,
    BookingStatus,
    Brief,
    Candidate,
    IndexedTag,
    OfferingSpec,
    PathwaySpec,
)


Role = Literal["buyer", "maker"]
WorkKind = Literal["Product", "Project"]
EnquiryKind = Literal["Information", "Quotation"]
EnquiryStatus = Literal["sent", "replied"]
DecisionType = Literal["quote_requested", "approved"]


class AuthMe(BaseModel):
    uid: str
    email: str | None = None
    role: Role
    maker_id: str | None = None
    auth_mode: Literal["firebase", "local_dev"]


class DevAccountOption(BaseModel):
    uid: str
    token: str
    role: Role
    label: str
    maker_id: str | None = None


class ShowcaseWorkOut(BaseModel):
    id: str
    maker_id: str
    kind: WorkKind
    title: str
    description: str


class ShowcaseWorkCreate(BaseModel):
    kind: WorkKind
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=2000)


class ShowcaseWorkUpdate(BaseModel):
    kind: WorkKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, min_length=1, max_length=2000)


class OfferingCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    offering_kind: Literal["rate", "custom_est"]
    skill: str = Field(min_length=1, max_length=80)
    material: str | None = Field(default=None, max_length=80)
    unit: str = Field(default="piece", min_length=1, max_length=40)
    daily_rate: int | None = Field(default=None, gt=0)
    available_units: int | None = Field(default=None, ge=0)
    booked_days: int = Field(default=0, ge=0)
    booked_units: int = Field(default=0, ge=0)
    capacity_confirmed: bool = True
    lead_days_min: int | None = Field(default=None, ge=0)
    lead_days_max: int | None = Field(default=None, ge=0)
    unit_price_lkr: int | None = Field(default=None, ge=0)
    est_note: str | None = Field(default=None, max_length=500)


class OfferingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    offering_kind: Literal["rate", "custom_est"] | None = None
    skill: str | None = Field(default=None, min_length=1, max_length=80)
    material: str | None = Field(default=None, max_length=80)
    unit: str | None = Field(default=None, min_length=1, max_length=40)
    daily_rate: int | None = Field(default=None, gt=0)
    available_units: int | None = Field(default=None, ge=0)
    booked_days: int | None = Field(default=None, ge=0)
    booked_units: int | None = Field(default=None, ge=0)
    capacity_confirmed: bool | None = None
    lead_days_min: int | None = Field(default=None, ge=0)
    lead_days_max: int | None = Field(default=None, ge=0)
    unit_price_lkr: int | None = Field(default=None, ge=0)
    est_note: str | None = Field(default=None, max_length=500)


class MakerCapabilities(BaseModel):
    skill: str = ""
    material: str | None = None
    unit: str = "piece"
    available_units: int | None = Field(default=None, ge=0)
    lead_days: int | None = Field(default=None, ge=0)
    unit_price_lkr: int | None = Field(default=None, ge=0)


class MakerPublicOut(BaseModel):
    id: str
    display_name: str
    craft: str
    locality: str
    services: str
    bio: str
    capabilities: MakerCapabilities = Field(default_factory=MakerCapabilities)
    works: list[ShowcaseWorkOut] = Field(default_factory=list)
    offerings: list[OfferingSpec] = Field(default_factory=list)
    indexed_tags: list[IndexedTag] = Field(default_factory=list)


class MakerProfileUpdate(BaseModel):
    display_name: str = Field(
        min_length=1,
        max_length=120,
        validation_alias=AliasChoices("display_name", "displayName", "name"),
    )
    craft: str | None = Field(default=None, max_length=120)
    locality: str | None = Field(default=None, max_length=120)
    services: str | None = Field(default=None, max_length=2000)
    bio: str | None = Field(default=None, max_length=2000)


class RequestCreate(BaseModel):
    brief: Brief


class RequestRefine(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)
    brief_updates: Brief | None = None
    extra_notes: str = Field(default="", max_length=2000)


class DecisionCreate(BaseModel):
    decision: DecisionType


class RequestRunResult(BaseModel):
    questions: list[str] = Field(default_factory=list)
    candidates: list[Candidate] = Field(default_factory=list)
    assessment: Assessment | None = None
    mode: str = "fixture"
    pathways: list[PathwaySpec] = Field(default_factory=list)
    decomposed_skills: list[str] = Field(default_factory=list)
    uncovered_tasks: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    agent_messages: list[dict[str, Any]] = Field(default_factory=list)


class RequestOut(BaseModel):
    id: str
    buyer_uid: str
    brief: Brief
    result: RequestRunResult
    trace: list[str]
    decision: DecisionType | None = None
    created_at: datetime
    updated_at: datetime


class PlanPreviewOut(BaseModel):
    brief: Brief
    result: RequestRunResult
    trace: list[str]


class EnquiryCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    maker_id: str = Field(
        min_length=1,
        validation_alias=AliasChoices("maker_id", "makerId"),
    )
    kind: EnquiryKind
    idea: str = Field(min_length=1, max_length=4000)
    work_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("work_id", "workId"),
    )
    request_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("request_id", "requestId"),
    )


class EnquiryReplyCreate(BaseModel):
    reply_text: str = Field(
        min_length=1,
        max_length=4000,
        validation_alias=AliasChoices("reply_text", "replyText", "reply"),
    )
    indicative_price_lkr: int | None = Field(
        default=None,
        ge=0,
        validation_alias=AliasChoices("indicative_price_lkr", "indicativePriceLkr"),
    )
    terms: str = Field(default="", max_length=1000)
    timing: str = Field(default="", max_length=400)


class EnquiryOut(BaseModel):
    id: str
    maker_id: str
    maker_name: str
    sender_label: str
    kind: EnquiryKind
    idea: str
    work_id: str | None = None
    work_title: str | None = None
    request_id: str | None = None
    status: EnquiryStatus
    reply_text: str = ""
    indicative_price_lkr: int | None = None
    terms: str = ""
    timing: str = ""
    created_at: datetime
    replied_at: datetime | None = None
    booking: BookingSpec | None = None


class EnquiryAcceptCreate(BaseModel):
    start_date: date
    end_date: date
    offering_id: str | None = None
    reserved_units: int = Field(default=0, ge=0)
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _validate_dates(self) -> "EnquiryAcceptCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class BookingUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    reserved_units: int | None = Field(default=None, ge=0)
    status: BookingStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class PublicCalendarSlot(BaseModel):
    booking_id: str
    maker_id: str
    offering_id: str | None = None
    start_date: date
    end_date: date
    reserved_units: int = 0
    status: Literal["accepted", "in_progress", "blocked"]
    label: str


class MakerCalendarOut(BaseModel):
    maker_id: str
    display_name: str
    bookings: list[PublicCalendarSlot] = Field(default_factory=list)


class MakerExposureOut(BaseModel):
    maker_id: str
    display_name: str
    craft: str
    candidate_appearances: int = 0
    assigned_plans: int = 0
    enquiries_received: int = 0


class OutcomeSummaryOut(BaseModel):
    total_requests: int = 0
    feasible_count: int = 0
    needs_confirmation_count: int = 0
    infeasible_count: int = 0
    clarifying_count: int = 0
    simulated_quote_requested: int = 0
    simulated_approved: int = 0
    enquiries_sent: int = 0
    enquiries_replied: int = 0
    estimated_count: int = 0
    confirmed_count: int = 0
    maker_exposure: list[MakerExposureOut] = Field(default_factory=list)
