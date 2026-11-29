"""Versioned /api/v1 HTTP endpoints owned by Role A."""
from fastapi import APIRouter, Depends, HTTPException, Query, status

from project.api.agent_runner import run_request_pipeline
from project.api.auth import (
    CurrentUser,
    get_current_user,
    list_dev_accounts,
    require_buyer,
    require_maker,
)
from project.api.config import Settings, get_settings
from project.api.schemas import (
    AuthMe,
    BookingUpdate,
    DecisionCreate,
    DevAccountOption,
    EnquiryAcceptCreate,
    EnquiryCreate,
    EnquiryOut,
    EnquiryReplyCreate,
    MakerCalendarOut,
    MakerProfileUpdate,
    MakerPublicOut,
    OfferingCreate,
    OfferingUpdate,
    OutcomeSummaryOut,
    PlanPreviewOut,
    PublicCalendarSlot,
    RequestCreate,
    RequestOut,
    RequestRefine,
    ShowcaseWorkCreate,
    ShowcaseWorkOut,
    ShowcaseWorkUpdate,
)
from project.api.store import MarketplaceStore, get_store
from project.contracts.models import BookingCreate, BookingSpec, Brief, OfferingSpec

router = APIRouter(prefix="/api/v1", tags=["v1"])


@router.get("/dev/accounts", response_model=list[DevAccountOption])
def dev_accounts(settings: Settings = Depends(get_settings)) -> list[DevAccountOption]:
    if not settings.allow_local_dev_auth:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available.")
    return list_dev_accounts()


@router.get("/me", response_model=AuthMe)
def me(user: CurrentUser = Depends(get_current_user)) -> AuthMe:
    return AuthMe(
        uid=user.uid,
        email=user.email,
        role=user.role,
        maker_id=user.maker_id,
        auth_mode="firebase" if user.auth_mode == "firebase" else "local_dev",
    )


@router.get("/makers", response_model=list[MakerPublicOut])
def list_makers(
    q: str = Query(default="", max_length=200),
    kind: str = Query(default="All", max_length=32),
    store: MarketplaceStore = Depends(get_store),
) -> list[MakerPublicOut]:
    return store.list_makers(query=q, work_kind=kind)


@router.get("/makers/me", response_model=MakerPublicOut)
def get_my_maker_profile(
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> MakerPublicOut:
    maker = store.get_maker(user.maker_id)  # type: ignore[arg-type]
    if not maker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maker profile not found.")
    return maker


@router.patch("/makers/me", response_model=MakerPublicOut)
def update_my_maker_profile(
    patch: MakerProfileUpdate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> MakerPublicOut:
    return store.update_maker_profile(user.maker_id, patch)  # type: ignore[arg-type]


@router.post("/makers/me/works", response_model=ShowcaseWorkOut, status_code=status.HTTP_201_CREATED)
def add_my_maker_work(
    work: ShowcaseWorkCreate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> ShowcaseWorkOut:
    return store.add_maker_work(user.maker_id, work)  # type: ignore[arg-type]


@router.patch("/makers/me/works/{work_id}", response_model=ShowcaseWorkOut)
def update_my_maker_work(
    work_id: str,
    patch: ShowcaseWorkUpdate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> ShowcaseWorkOut:
    try:
        return store.update_maker_work(user.maker_id, work_id, patch)  # type: ignore[arg-type]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/makers/me/offerings", response_model=list[OfferingSpec])
def list_my_maker_offerings(
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> list[OfferingSpec]:
    return store.list_maker_offerings(user.maker_id)  # type: ignore[arg-type]


@router.post("/makers/me/offerings", response_model=OfferingSpec, status_code=status.HTTP_201_CREATED)
def create_my_maker_offering(
    offering: OfferingCreate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> OfferingSpec:
    return store.create_maker_offering(user.maker_id, offering)  # type: ignore[arg-type]


@router.patch("/makers/me/offerings/{offering_id}", response_model=OfferingSpec)
def update_my_maker_offering(
    offering_id: str,
    patch: OfferingUpdate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> OfferingSpec:
    try:
        return store.update_maker_offering(user.maker_id, offering_id, patch)  # type: ignore[arg-type]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/makers/me/bookings", response_model=list[BookingSpec])
def list_my_maker_bookings(
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> list[BookingSpec]:
    return store.list_bookings_for_maker(user.maker_id)  # type: ignore[arg-type]


@router.post("/makers/me/bookings", response_model=BookingSpec, status_code=status.HTTP_201_CREATED)
def create_my_maker_booking(
    payload: BookingCreate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> BookingSpec:
    try:
        return store.create_maker_booking(user.maker_id, payload)  # type: ignore[arg-type]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/makers/me/bookings/{booking_id}", response_model=BookingSpec)
def update_my_maker_booking(
    booking_id: str,
    patch: BookingUpdate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> BookingSpec:
    try:
        return store.update_maker_booking(user.maker_id, booking_id, patch)  # type: ignore[arg-type]
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/makers/{maker_id}", response_model=MakerPublicOut)
def get_maker(
    maker_id: str,
    store: MarketplaceStore = Depends(get_store),
) -> MakerPublicOut:
    maker = store.get_maker(maker_id)
    if not maker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maker not found.")
    return maker


@router.get("/makers/{maker_id}/calendar", response_model=MakerCalendarOut)
def get_maker_calendar(
    maker_id: str,
    store: MarketplaceStore = Depends(get_store),
) -> MakerCalendarOut:
    maker = store.get_maker(maker_id)
    if not maker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maker not found.")
    active = store.list_active_bookings(maker_id=maker_id)
    slots = [
        PublicCalendarSlot(
            booking_id=b.booking_id,
            maker_id=b.maker_id,
            offering_id=b.offering_id,
            start_date=b.start_date,
            end_date=b.end_date,
            reserved_units=b.reserved_units,
            status=b.status,  # type: ignore[arg-type]
            label="Studio blocked" if b.status == "blocked" else "Booked project",
        )
        for b in active
    ]
    return MakerCalendarOut(maker_id=maker.id, display_name=maker.display_name, bookings=slots)


@router.get("/outcomes", response_model=OutcomeSummaryOut)
def outcome_summary(store: MarketplaceStore = Depends(get_store)) -> OutcomeSummaryOut:
    return store.get_outcome_summary()


@router.post("/discovery/plan", response_model=PlanPreviewOut)
def preview_plan(
    payload: RequestCreate,
    store: MarketplaceStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> PlanPreviewOut:
    """Stateless Discovery + Feasibility evaluation available to any user."""
    makers = store.list_makers()
    result, trace = run_request_pipeline(
        payload.brief,
        makers,
        mode=settings.model_provider,
        exposure_counts=store.get_exposure_counts(),
        bookings=store.list_active_bookings(),
    )
    return PlanPreviewOut(brief=payload.brief, result=result, trace=trace)


@router.post("/requests", response_model=RequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: RequestCreate,
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> RequestOut:
    makers = store.list_makers()
    result, trace = run_request_pipeline(
        payload.brief,
        makers,
        mode=settings.model_provider,
        exposure_counts=store.get_exposure_counts(),
        bookings=store.list_active_bookings(),
    )
    return store.create_request(user.uid, payload.brief, result, trace)


@router.get("/requests", response_model=list[RequestOut])
def list_my_requests(
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
) -> list[RequestOut]:
    return store.list_requests_for_buyer(user.uid)


@router.get("/requests/{request_id}", response_model=RequestOut)
def get_request(
    request_id: str,
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
) -> RequestOut:
    req = store.get_request(request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.buyer_uid != user.uid:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to read this request.")
    return req


@router.post("/requests/{request_id}/refine", response_model=RequestOut)
def refine_request(
    request_id: str,
    payload: RequestRefine,
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> RequestOut:
    req = store.get_request(request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.buyer_uid != user.uid:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to refine this request.")

    merged = req.brief.model_dump()
    if payload.brief_updates:
        for k, v in payload.brief_updates.model_dump(exclude_unset=True).items():
            if v is not None:
                merged[k] = v
    extra_parts = [f"{k}: {v}" for k, v in payload.answers.items() if v.strip()]
    if payload.extra_notes.strip():
        extra_parts.append(payload.extra_notes.strip())
    if extra_parts:
        merged["idea"] = f"{merged['idea']} ({'; '.join(extra_parts)})"

    updated_brief = Brief.model_validate(merged)
    makers = store.list_makers()
    result, new_trace = run_request_pipeline(
        updated_brief,
        makers,
        mode=settings.model_provider,
        exposure_counts=store.get_exposure_counts(),
        bookings=store.list_active_bookings(),
    )
    combined_trace = [*req.trace, "Buyer refined the brief.", *new_trace]
    return store.update_request_run(request_id, updated_brief, result, combined_trace)


@router.post("/requests/{request_id}/decision", response_model=RequestOut)
def decide_request(
    request_id: str,
    payload: DecisionCreate,
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
) -> RequestOut:
    req = store.get_request(request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.buyer_uid != user.uid:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to update this request.")
    return store.set_request_decision(request_id, payload.decision)


@router.post("/enquiries", response_model=EnquiryOut, status_code=status.HTTP_201_CREATED)
def create_enquiry(
    payload: EnquiryCreate,
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
) -> EnquiryOut:
    maker = store.get_maker(payload.maker_id)
    if not maker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipient workshop not found.")
    try:
        return store.create_enquiry(user.uid, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/me/enquiries", response_model=list[EnquiryOut])
def my_enquiries(
    user: CurrentUser = Depends(get_current_user),
    store: MarketplaceStore = Depends(get_store),
) -> list[EnquiryOut]:
    if user.role == "buyer":
        return store.list_enquiries_for_buyer(user.uid)
    if user.role == "maker" and user.maker_id:
        return store.list_enquiries_for_maker(user.maker_id)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account cannot access enquiries.")


@router.post("/enquiries/{enquiry_id}/reply", response_model=EnquiryOut)
def reply_enquiry(
    enquiry_id: str,
    payload: EnquiryReplyCreate,
    user: CurrentUser = Depends(require_maker),
    store: MarketplaceStore = Depends(get_store),
) -> EnquiryOut:
    found = store.get_enquiry(enquiry_id)
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")
    enquiry, _ = found
    if enquiry.maker_id != user.maker_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the addressed workshop can reply to this enquiry.",
        )
    try:
        return store.reply_to_enquiry(enquiry_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/enquiries/{enquiry_id}/accept", response_model=BookingSpec, status_code=status.HTTP_201_CREATED)
def accept_enquiry(
    enquiry_id: str,
    payload: EnquiryAcceptCreate,
    user: CurrentUser = Depends(require_buyer),
    store: MarketplaceStore = Depends(get_store),
) -> BookingSpec:
    try:
        return store.accept_enquiry(enquiry_id, user.uid, payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
