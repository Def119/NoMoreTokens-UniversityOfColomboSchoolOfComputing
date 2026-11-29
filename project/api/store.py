"""Persistence layer for MakeWise (Neon PostgreSQL and seeded local memory store)."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from typing import Protocol
import uuid

import psycopg
from psycopg.rows import dict_row

from project.api.config import get_settings
from project.api.schemas import (
    BookingUpdate,
    DecisionType,
    EnquiryAcceptCreate,
    EnquiryCreate,
    EnquiryOut,
    EnquiryReplyCreate,
    MakerCapabilities,
    MakerExposureOut,
    MakerProfileUpdate,
    MakerPublicOut,
    OfferingCreate,
    OfferingUpdate,
    OutcomeSummaryOut,
    RequestOut,
    RequestRunResult,
    Role,
    ShowcaseWorkCreate,
    ShowcaseWorkOut,
    ShowcaseWorkUpdate,
)
from project.contracts.models import BookingCreate, BookingSpec, Brief, IndexedTag, OfferingSpec
from project.discovery.indexer import reindex_work_if_stale


class MarketplaceStore(Protocol):
    def get_account(self, uid: str) -> tuple[Role, str | None] | None: ...
    def list_makers(self, query: str = "", work_kind: str = "All") -> list[MakerPublicOut]: ...
    def get_maker(self, maker_id: str) -> MakerPublicOut | None: ...
    def update_maker_profile(self, maker_id: str, patch: MakerProfileUpdate) -> MakerPublicOut: ...
    def add_maker_work(self, maker_id: str, work: ShowcaseWorkCreate) -> ShowcaseWorkOut: ...
    def update_maker_work(self, maker_id: str, work_id: str, patch: ShowcaseWorkUpdate) -> ShowcaseWorkOut: ...
    def list_maker_offerings(self, maker_id: str) -> list[OfferingSpec]: ...
    def create_maker_offering(self, maker_id: str, payload: OfferingCreate) -> OfferingSpec: ...
    def update_maker_offering(self, maker_id: str, offering_id: str, patch: OfferingUpdate) -> OfferingSpec: ...
    def create_request(
        self,
        buyer_uid: str,
        brief: Brief,
        result: RequestRunResult,
        trace: list[str],
    ) -> RequestOut: ...
    def get_request(self, request_id: str) -> RequestOut | None: ...
    def list_requests_for_buyer(self, buyer_uid: str) -> list[RequestOut]: ...
    def update_request_run(
        self,
        request_id: str,
        brief: Brief,
        result: RequestRunResult,
        trace: list[str],
    ) -> RequestOut: ...
    def set_request_decision(self, request_id: str, decision: DecisionType) -> RequestOut: ...
    def create_enquiry(self, buyer_uid: str, payload: EnquiryCreate) -> EnquiryOut: ...
    def list_enquiries_for_buyer(self, buyer_uid: str) -> list[EnquiryOut]: ...
    def list_enquiries_for_maker(self, maker_id: str) -> list[EnquiryOut]: ...
    def get_enquiry(self, enquiry_id: str) -> tuple[EnquiryOut, str] | None: ...
    def reply_to_enquiry(self, enquiry_id: str, reply: EnquiryReplyCreate) -> EnquiryOut: ...
    def list_active_bookings(self, maker_id: str | None = None) -> list[BookingSpec]: ...
    def list_bookings_for_maker(self, maker_id: str) -> list[BookingSpec]: ...
    def create_maker_booking(self, maker_id: str, payload: BookingCreate) -> BookingSpec: ...
    def update_maker_booking(self, maker_id: str, booking_id: str, patch: BookingUpdate) -> BookingSpec: ...
    def accept_enquiry(self, enquiry_id: str, buyer_uid: str, payload: EnquiryAcceptCreate) -> BookingSpec: ...
    def get_outcome_summary(self) -> OutcomeSummaryOut: ...
    def get_exposure_counts(self) -> dict[str, int]: ...


def _seed_makers() -> dict[str, MakerPublicOut]:
    rows = [
        MakerPublicOut(
            id="forge",
            display_name="Kelani Metal Studio",
            craft="Metalwork",
            locality="Kelaniya",
            services="Custom mounts, welded steel supports, and display frames",
            bio="Custom mounts and display frames.",
            capabilities=MakerCapabilities(
                skill="Metalwork", material="steel", unit="piece",
                available_units=10, lead_days=10, unit_price_lkr=18000,
            ),
            works=[
                ShowcaseWorkOut(
                    id="frame", maker_id="forge", kind="Project",
                    title="Steel display frame",
                    description="Welded steel supports for a freestanding exhibition piece.",
                ),
            ],
        ),
        MakerPublicOut(
            id="cast",
            display_name="Form Studio",
            craft="Sculpture",
            locality="Dehiwala",
            services="Resin casting, sculptural inlays, and decorative objects",
            bio="Small decorative objects and commissioned figures.",
            capabilities=MakerCapabilities(
                skill="Resin casting", material="epoxy resin", unit="piece",
                available_units=6, lead_days=14, unit_price_lkr=22000,
            ),
            works=[
                ShowcaseWorkOut(
                    id="inlay", maker_id="cast", kind="Project",
                    title="Translucent river inlay",
                    description="Cast pigmented epoxy resin into a carved channel for a commissioned sculpture.",
                ),
            ],
        ),
        MakerPublicOut(
            id="wood",
            display_name="Kotte Wood Studio",
            craft="Woodwork",
            locality="Kotte",
            services="Timber displays, fitted shelving, and wooden rails",
            bio="Small timber displays and fitted shelving for shops and cafés.",
            capabilities=MakerCapabilities(
                skill="Woodwork", material="wood", unit="piece",
                available_units=8, lead_days=10, unit_price_lkr=15000,
            ),
            works=[
                ShowcaseWorkOut(
                    id="rail", maker_id="wood", kind="Product",
                    title="Oak display rail",
                    description="A slim wooden rail with pegs for rotating prints.",
                ),
                ShowcaseWorkOut(
                    id="shelf", maker_id="wood", kind="Project",
                    title="Café wall shelving",
                    description="Made-to-measure shelves for a narrow café wall.",
                ),
            ],
        ),
        MakerPublicOut(
            id="paint",
            display_name="Brush House",
            craft="Painting",
            locality="Colombo 05",
            services="Hand-painted signs, illustrated wooden panels, and wall murals",
            bio="Hand-painted signs, illustrated panels and wall art.",
            capabilities=MakerCapabilities(
                skill="Painting", material="acrylic", unit="piece",
                available_units=5, lead_days=7, unit_price_lkr=14000,
            ),
            works=[
                ShowcaseWorkOut(
                    id="sign", maker_id="paint", kind="Product",
                    title="Painted menu board",
                    description="Hand lettering and a painted finish on a wooden board.",
                ),
                ShowcaseWorkOut(
                    id="mural", maker_id="paint", kind="Project",
                    title="Botanical wall mural",
                    description="A plant illustration scaled to a café entrance.",
                ),
            ],
        ),
        MakerPublicOut(
            id="maker-x",
            display_name="Loom Lane",
            craft="Sewing",
            locality="Nugegoda",
            services="Small-batch cotton bags, aprons, and stitched canvas accessories",
            bio="Cotton bags and aprons made in small batches.",
            capabilities=MakerCapabilities(
                skill="sewing", material="cotton", unit="bag",
                available_units=120, lead_days=12, unit_price_lkr=650,
            ),
            works=[
                ShowcaseWorkOut(
                    id="sample-x", maker_id="maker-x", kind="Product",
                    title="Cotton tote bag",
                    description="Reinforced handles and plain cotton fabric.",
                ),
                ShowcaseWorkOut(
                    id="batch", maker_id="maker-x", kind="Project",
                    title="Market tote batch",
                    description="A repeat sewn run of cotton bags with stitched seams for a weekend market.",
                ),
            ],
        ),
        MakerPublicOut(
            id="maker-y",
            display_name="Taprobane Stitch",
            craft="Sewing",
            locality="Maharagama",
            services="Plain cotton shopping bags and batch textile runs",
            bio="Overflow and batch sewing for plain cotton shopping bags and market totes.",
            capabilities=MakerCapabilities(
                skill="sewing", material="cotton", unit="bag",
                available_units=80, lead_days=14, unit_price_lkr=700,
            ),
            works=[
                ShowcaseWorkOut(
                    id="sample-y", maker_id="maker-y", kind="Product",
                    title="Plain cotton shopping bags",
                    description="Clean stitched cotton shopping bags ready for medium batch runs.",
                ),
            ],
        ),
        MakerPublicOut(
            id="wood-display",
            display_name="Dehiwala Timber Works",
            craft="Woodwork",
            locality="Dehiwala",
            services="Cut mahogany display stands and modular counter risers for cafés",
            bio="Cut mahogany display stands and modular counter risers for cafés.",
            capabilities=MakerCapabilities(
                skill="Woodwork", material="wood", unit="stand",
                available_units=25, lead_days=11, unit_price_lkr=2400,
            ),
            works=[
                ShowcaseWorkOut(
                    id="timber-stand", maker_id="wood-display", kind="Product",
                    title="Cut wooden display stands",
                    description="Precision woodwork stands cut from seasoned timber for bakery counters.",
                ),
            ],
        ),
        MakerPublicOut(
            id="cafe-clay",
            display_name="Nawala Clay & Signworks",
            craft="Painting",
            locality="Nawala",
            services="Hand-painted ceramic accent tiles and bespoke café wall plaques",
            bio="Hand-painted ceramic accent tiles and bespoke café wall plaques.",
            capabilities=MakerCapabilities(
                skill="Painting", material="ceramic", unit="tile",
                available_units=40, lead_days=12, unit_price_lkr=950,
            ),
            works=[
                ShowcaseWorkOut(
                    id="clay-tiles", maker_id="cafe-clay", kind="Project",
                    title="Hand-painted café wall tiles",
                    description="Botanical painted wall art tiles fired for indoor café installations.",
                ),
            ],
        ),
        MakerPublicOut(
            id="textile-apron",
            display_name="Wellawatte Stitch Co.",
            craft="Sewing",
            locality="Colombo 06",
            services="Heavyweight stitched canvas aprons and café staff uniforms",
            bio="Heavyweight stitched canvas aprons and café staff uniforms.",
            capabilities=MakerCapabilities(
                skill="sewing", material="canvas", unit="apron",
                available_units=45, lead_days=9, unit_price_lkr=1850,
            ),
            works=[
                ShowcaseWorkOut(
                    id="apron-canvas", maker_id="textile-apron", kind="Product",
                    title="Barista canvas apron",
                    description="Double-stitched canvas apron with reinforced pocket seams.",
                ),
            ],
        ),
        MakerPublicOut(
            id="textile-unconfirmed",
            display_name="Moratuwa Tailors",
            craft="Sewing",
            locality="Moratuwa",
            services="Custom cotton pouches and sewn event packaging",
            bio="Custom cotton pouches and sewn event packaging.",
            capabilities=MakerCapabilities(
                skill="sewing", material="cotton", unit="bag",
                available_units=None, lead_days=None, unit_price_lkr=None,
            ),
            works=[
                ShowcaseWorkOut(
                    id="cotton-drawstring", maker_id="textile-unconfirmed", kind="Project",
                    title="Cotton drawstring pouches",
                    description="Sewn unbleached cotton pouches for boutique retail packaging.",
                ),
            ],
        ),
        MakerPublicOut(
            id="ornament-brass",
            display_name="Pettah Brass Craft",
            craft="Metalwork",
            locality="Colombo 11",
            services="Handmade forged brass event ornaments and commemorative medallions",
            bio="Handmade forged brass event ornaments and commemorative tags.",
            capabilities=MakerCapabilities(
                skill="Metalwork", material="brass", unit="piece",
                available_units=60, lead_days=10, unit_price_lkr=1100,
            ),
            works=[
                ShowcaseWorkOut(
                    id="brass-ornament", maker_id="ornament-brass", kind="Product",
                    title="Forged brass event ornament",
                    description="Hand-forged brass medallion finished for corporate gifting.",
                ),
            ],
        ),
        MakerPublicOut(
            id="craft-gift",
            display_name="Borella Paper & Brush",
            craft="Arts and crafts",
            locality="Colombo 08",
            services="Hand-painted wooden gift boxes and botanical illustrations",
            bio="Hand-painted gift boxes and botanical illustrations on wood.",
            capabilities=MakerCapabilities(
                skill="Painting", material="wood", unit="piece",
                available_units=30, lead_days=8, unit_price_lkr=1600,
            ),
            works=[
                ShowcaseWorkOut(
                    id="painted-gift", maker_id="craft-gift", kind="Product",
                    title="Hand-painted wooden keepsake box",
                    description="Small wooden gift box with hand-painted floral motif.",
                ),
            ],
        ),
        MakerPublicOut(
            id="metal-ornament",
            display_name="Kandy Road Metalcraft",
            craft="Metalwork",
            locality="Kadawatha",
            services="Custom welded steel frames and architectural metalwork arches",
            bio="Custom welded steel frames and architectural metalwork arches.",
            capabilities=MakerCapabilities(
                skill="Metalwork", material="steel", unit="piece",
                available_units=15, lead_days=12, unit_price_lkr=16500,
            ),
            works=[
                ShowcaseWorkOut(
                    id="steel-arch", maker_id="metal-ornament", kind="Project",
                    title="Welded steel garden arch",
                    description="Custom welded metal fabrication for indoor and patio installations.",
                ),
            ],
        ),
        MakerPublicOut(
            id="textile-linen",
            display_name="Mount Lavinia Looms",
            craft="Sewing",
            locality="Mount Lavinia",
            services="Small-batch sewing of plain cotton totes and shopping bags",
            bio="Small-batch sewing of plain cotton totes and shopping bags.",
            capabilities=MakerCapabilities(
                skill="sewing", material="cotton", unit="bag",
                available_units=90, lead_days=13, unit_price_lkr=680,
            ),
            works=[
                ShowcaseWorkOut(
                    id="linen-tote", maker_id="textile-linen", kind="Product",
                    title="Sewn cotton market tote",
                    description="Small-batch sewing of sturdy cotton totes with reinforced handles.",
                ),
            ],
        ),
    ]
    return {m.id: m for m in rows}


def _seed_offerings() -> dict[str, OfferingSpec]:
    specs = [
        OfferingSpec(offering_id="off-wood-custom", maker_id="wood", title="Custom fitted café shelving & timber rails", offering_kind="custom_est", skill="Woodwork", material="wood", unit="piece", available_units=8, lead_days_min=7, lead_days_max=14, unit_price_lkr=15000, est_note="Lead time varies with wall fitting and timber finish."),
        OfferingSpec(offering_id="off-paint-custom", maker_id="paint", title="Custom botanical wall murals & menu signs", offering_kind="custom_est", skill="Painting", material="acrylic", unit="piece", available_units=5, lead_days_min=5, lead_days_max=10, unit_price_lkr=14000, est_note="Estimated around wall prep and drying coats."),
        OfferingSpec(offering_id="off-forge-custom", maker_id="forge", title="Welded steel display frames & mounts", offering_kind="custom_est", skill="Metalwork", material="steel", unit="piece", available_units=10, lead_days_min=7, lead_days_max=14, unit_price_lkr=18000, est_note="Depends on weld joints and powder-coat cure window."),
        OfferingSpec(offering_id="off-cast-custom", maker_id="cast", title="Pigmented epoxy resin inlays & custom figures", offering_kind="custom_est", skill="Resin casting", material="epoxy resin", unit="piece", available_units=6, lead_days_min=10, lead_days_max=18, unit_price_lkr=22000, est_note="Includes mold curing and multi-pour finishing."),
        OfferingSpec(offering_id="off-wood-display-rate", maker_id="wood-display", title="Modular mahogany counter display stands", offering_kind="rate", skill="Woodwork", material="wood", unit="stand", daily_rate=3, available_units=25, lead_days_min=4, lead_days_max=11, unit_price_lkr=2400, est_note="Approx. 3 stands/day from seasoned stock."),
        OfferingSpec(offering_id="off-cafe-clay-rate", maker_id="cafe-clay", title="Hand-painted ceramic café wall tiles", offering_kind="rate", skill="Painting", material="ceramic", unit="tile", daily_rate=4, available_units=40, lead_days_min=5, lead_days_max=12, unit_price_lkr=950, est_note="Kiln batches of roughly 4 painted tiles/day."),
        OfferingSpec(offering_id="off-maker-x-rate", maker_id="maker-x", title="Cotton tote bag batch sewing", offering_kind="rate", skill="sewing", material="cotton", unit="bag", daily_rate=10, available_units=120, lead_days_min=3, lead_days_max=12, unit_price_lkr=650, est_note="Approx. 10 cotton totes/day up to 120 bags per run."),
        OfferingSpec(offering_id="off-maker-y-rate", maker_id="maker-y", title="Overflow cotton shopping bag batch", offering_kind="rate", skill="sewing", material="cotton", unit="bag", daily_rate=8, available_units=80, lead_days_min=4, lead_days_max=14, unit_price_lkr=700, est_note="Approx. 8 plain cotton bags/day."),
        OfferingSpec(offering_id="off-textile-apron-rate", maker_id="textile-apron", title="Double-stitched canvas café aprons", offering_kind="rate", skill="sewing", material="canvas", unit="apron", daily_rate=5, available_units=45, lead_days_min=3, lead_days_max=9, unit_price_lkr=1850, est_note="Approx. 5 aprons/day."),
        OfferingSpec(offering_id="off-textile-unconfirmed-est", maker_id="textile-unconfirmed", title="Custom sewn cotton pouches (est on spec)", offering_kind="custom_est", skill="sewing", material="cotton", unit="bag", available_units=None, lead_days_min=7, lead_days_max=18, unit_price_lkr=None, est_note="Confirm stitching spec, batch count, and fabric grade for quote."),
        OfferingSpec(offering_id="off-ornament-brass-rate", maker_id="ornament-brass", title="Forged brass event medallions", offering_kind="rate", skill="Metalwork", material="brass", unit="piece", daily_rate=6, available_units=60, lead_days_min=4, lead_days_max=10, unit_price_lkr=1100, est_note="Approx. 6 forged ornaments/day."),
        OfferingSpec(offering_id="off-craft-gift-rate", maker_id="craft-gift", title="Hand-painted wooden keepsake boxes", offering_kind="rate", skill="Painting", material="wood", unit="piece", daily_rate=4, available_units=30, lead_days_min=3, lead_days_max=8, unit_price_lkr=1600, est_note="Approx. 4 painted boxes/day."),
        OfferingSpec(offering_id="off-metal-ornament-custom", maker_id="metal-ornament", title="Custom welded steel architectural frames", offering_kind="custom_est", skill="Metalwork", material="steel", unit="piece", available_units=15, lead_days_min=8, lead_days_max=15, unit_price_lkr=16500, est_note="Estimated based on span and site anchor requirements."),
        OfferingSpec(offering_id="off-textile-linen-rate", maker_id="textile-linen", title="Small-batch sewn cotton market totes", offering_kind="rate", skill="sewing", material="cotton", unit="bag", daily_rate=10, available_units=90, lead_days_min=4, lead_days_max=13, unit_price_lkr=680, est_note="Approx. 10 sewn totes/day."),
    ]
    return {s.offering_id: s for s in specs}


def _maker_context_text(maker: MakerPublicOut, offerings: list[OfferingSpec] | None = None) -> str:
    parts = [f"{maker.craft}. {maker.services} {maker.bio}".strip()]
    for off in offerings or []:
        parts.append(f"{off.title} ({off.skill} {off.material or ''})".strip())
    return " | ".join(p for p in parts if p)


def _filter_makers(makers: list[MakerPublicOut], query: str, work_kind: str) -> list[MakerPublicOut]:
    needle = query.strip().lower()
    kind_norm = work_kind.strip().lower()
    filtered: list[MakerPublicOut] = []
    for maker in makers:
        tags_by_item = {t.item_id: t for t in maker.indexed_tags}
        matching_works = []
        for w in maker.works:
            if kind_norm not in ("", "all") and w.kind.lower() != kind_norm:
                continue
            tag = tags_by_item.get(w.id)
            tag_text = (
                " ".join([tag.domain, *tag.skills, *tag.materials, *tag.keywords])
                if tag is not None
                else ""
            )
            haystack = " ".join([
                maker.display_name, maker.craft, maker.locality,
                maker.services, maker.bio, w.title, w.description, tag_text,
            ]).lower()
            if not needle or needle in haystack:
                matching_works.append(w)

        all_tag_text = " ".join(
            " ".join([t.domain, *t.skills, *t.materials, *t.keywords])
            for t in maker.indexed_tags
        )
        maker_matches_text = not needle or needle in " ".join([
            maker.display_name, maker.craft, maker.locality, maker.services, maker.bio, all_tag_text,
        ]).lower()
        if matching_works:
            filtered.append(maker.model_copy(update={"works": matching_works}))
        elif maker_matches_text and kind_norm in ("", "all") and not maker.works:
            filtered.append(maker)
    return filtered


@dataclass
class MemoryStore:
    accounts: dict[str, tuple[Role, str | None]] = field(default_factory=lambda: {
        "dev-buyer-1": ("buyer", None),
        "dev-buyer-2": ("buyer", None),
        "dev-maker-wood": ("maker", "wood"),
        "dev-maker-paint": ("maker", "paint"),
        "dev-maker-x": ("maker", "maker-x"),
    })
    makers: dict[str, MakerPublicOut] = field(default_factory=_seed_makers)
    offerings: dict[str, OfferingSpec] = field(default_factory=_seed_offerings)
    portfolio_tags: dict[str, IndexedTag] = field(default_factory=dict)
    requests: dict[str, RequestOut] = field(default_factory=dict)
    enquiries: dict[str, tuple[EnquiryOut, str]] = field(default_factory=dict)
    bookings: dict[str, BookingSpec] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.portfolio_tags:
            for maker_id in list(self.makers.keys()):
                self._reindex_maker_works(maker_id, mode="fixture")

    def _hydrate_maker(self, maker: MakerPublicOut) -> MakerPublicOut:
        maker_offerings = [o for o in self.offerings.values() if o.maker_id == maker.id]
        work_ids = {w.id for w in maker.works}
        maker_tags = [
            t for t in self.portfolio_tags.values()
            if t.maker_id == maker.id and t.item_id in work_ids
        ]
        return maker.model_copy(update={"offerings": maker_offerings, "indexed_tags": maker_tags})

    def _reindex_maker_works(self, maker_id: str, mode: str | None = None) -> None:
        maker = self.makers.get(maker_id)
        if maker is None:
            return
        maker_offerings = [o for o in self.offerings.values() if o.maker_id == maker_id]
        context = _maker_context_text(maker, maker_offerings)
        active_mode = mode if mode is not None else get_settings().model_provider
        for work in maker.works:
            existing = self.portfolio_tags.get(work.id)
            tag, _ = reindex_work_if_stale(
                context,
                work,
                maker_id=maker_id,
                existing_tag=existing,
                mode=active_mode,
            )
            self.portfolio_tags[work.id] = tag

    def get_account(self, uid: str) -> tuple[Role, str | None] | None:
        return self.accounts.get(uid)

    def list_makers(self, query: str = "", work_kind: str = "All") -> list[MakerPublicOut]:
        hydrated = [self._hydrate_maker(m) for m in self.makers.values()]
        return _filter_makers(hydrated, query, work_kind)

    def get_maker(self, maker_id: str) -> MakerPublicOut | None:
        maker = self.makers.get(maker_id)
        return self._hydrate_maker(maker) if maker is not None else None

    def update_maker_profile(self, maker_id: str, patch: MakerProfileUpdate) -> MakerPublicOut:
        maker = self.makers[maker_id]
        updated = maker.model_copy(update={
            "display_name": patch.display_name,
            "craft": patch.craft if patch.craft is not None and patch.craft.strip() else maker.craft,
            "locality": patch.locality if patch.locality is not None and patch.locality.strip() else maker.locality,
            "services": patch.services if patch.services is not None else maker.services,
            "bio": patch.bio if patch.bio is not None and patch.bio.strip() else maker.bio,
        })
        self.makers[maker_id] = updated
        self._reindex_maker_works(maker_id)
        return self._hydrate_maker(updated)

    def add_maker_work(self, maker_id: str, work: ShowcaseWorkCreate) -> ShowcaseWorkOut:
        maker = self.makers[maker_id]
        created = ShowcaseWorkOut(
            id=f"work-{uuid.uuid4().hex[:12]}",
            maker_id=maker_id,
            kind=work.kind,
            title=work.title.strip(),
            description=work.description.strip(),
        )
        self.makers[maker_id] = maker.model_copy(update={"works": [*maker.works, created]})
        self._reindex_maker_works(maker_id)
        return created

    def update_maker_work(self, maker_id: str, work_id: str, patch: ShowcaseWorkUpdate) -> ShowcaseWorkOut:
        maker = self.makers[maker_id]
        updated_work: ShowcaseWorkOut | None = None
        new_works: list[ShowcaseWorkOut] = []
        for w in maker.works:
            if w.id == work_id:
                updated_work = w.model_copy(update={
                    "kind": patch.kind if patch.kind is not None else w.kind,
                    "title": patch.title.strip() if patch.title is not None else w.title,
                    "description": patch.description.strip() if patch.description is not None else w.description,
                })
                new_works.append(updated_work)
            else:
                new_works.append(w)
        if updated_work is None:
            raise ValueError("Showcase work not found.")
        self.makers[maker_id] = maker.model_copy(update={"works": new_works})
        self._reindex_maker_works(maker_id)
        return updated_work

    def list_maker_offerings(self, maker_id: str) -> list[OfferingSpec]:
        return [o for o in self.offerings.values() if o.maker_id == maker_id]

    def create_maker_offering(self, maker_id: str, payload: OfferingCreate) -> OfferingSpec:
        offering = OfferingSpec(
            offering_id=f"off-{uuid.uuid4().hex[:10]}",
            maker_id=maker_id,
            title=payload.title.strip(),
            offering_kind=payload.offering_kind,
            skill=payload.skill.strip(),
            material=payload.material.strip() if payload.material else None,
            unit=payload.unit.strip(),
            daily_rate=payload.daily_rate,
            available_units=payload.available_units,
            booked_days=payload.booked_days,
            booked_units=payload.booked_units,
            capacity_confirmed=payload.capacity_confirmed,
            lead_days_min=payload.lead_days_min,
            lead_days_max=payload.lead_days_max,
            unit_price_lkr=payload.unit_price_lkr,
            est_note=payload.est_note.strip() if payload.est_note else None,
        )
        self.offerings[offering.offering_id] = offering
        self._reindex_maker_works(maker_id)
        return offering

    def update_maker_offering(self, maker_id: str, offering_id: str, patch: OfferingUpdate) -> OfferingSpec:
        existing = self.offerings.get(offering_id)
        if existing is None or existing.maker_id != maker_id:
            raise ValueError("Offering not found.")
        updates: dict = {}
        for field_name in (
            "title", "offering_kind", "skill", "material", "unit",
            "daily_rate", "available_units", "booked_days", "booked_units",
            "capacity_confirmed", "lead_days_min", "lead_days_max",
            "unit_price_lkr", "est_note",
        ):
            val = getattr(patch, field_name)
            if val is not None:
                updates[field_name] = val.strip() if isinstance(val, str) else val
        updated = existing.model_copy(update=updates)
        self.offerings[offering_id] = updated
        self._reindex_maker_works(maker_id)
        return updated

    def create_request(
        self,
        buyer_uid: str,
        brief: Brief,
        result: RequestRunResult,
        trace: list[str],
    ) -> RequestOut:
        now = datetime.now(timezone.utc)
        req_id = str(uuid.uuid4())
        record = RequestOut(
            id=req_id,
            buyer_uid=buyer_uid,
            brief=brief,
            result=result,
            trace=trace,
            decision=None,
            created_at=now,
            updated_at=now,
        )
        self.requests[req_id] = record
        return record

    def get_request(self, request_id: str) -> RequestOut | None:
        return self.requests.get(request_id)

    def list_requests_for_buyer(self, buyer_uid: str) -> list[RequestOut]:
        items = [r for r in self.requests.values() if r.buyer_uid == buyer_uid]
        return sorted(items, key=lambda r: r.updated_at, reverse=True)

    def update_request_run(
        self,
        request_id: str,
        brief: Brief,
        result: RequestRunResult,
        trace: list[str],
    ) -> RequestOut:
        existing = self.requests[request_id]
        updated = existing.model_copy(update={
            "brief": brief,
            "result": result,
            "trace": trace,
            "updated_at": datetime.now(timezone.utc),
        })
        self.requests[request_id] = updated
        return updated

    def set_request_decision(self, request_id: str, decision: DecisionType) -> RequestOut:
        existing = self.requests[request_id]
        updated = existing.model_copy(update={
            "decision": decision,
            "updated_at": datetime.now(timezone.utc),
        })
        self.requests[request_id] = updated
        return updated

    def create_enquiry(self, buyer_uid: str, payload: EnquiryCreate) -> EnquiryOut:
        maker = self.makers[payload.maker_id]
        work_title = None
        if payload.work_id:
            work = next((w for w in maker.works if w.id == payload.work_id), None)
            if not work:
                raise ValueError("Referenced work does not belong to recipient maker.")
            work_title = work.title
        if payload.request_id:
            req = self.requests.get(payload.request_id)
            if not req or req.buyer_uid != buyer_uid:
                raise ValueError("Referenced request does not belong to buyer.")

        now = datetime.now(timezone.utc)
        enquiry_id = str(uuid.uuid4())
        item = EnquiryOut(
            id=enquiry_id,
            maker_id=maker.id,
            maker_name=maker.display_name,
            sender_label=f"Buyer · {buyer_uid[:12]}",
            kind=payload.kind,
            idea=payload.idea.strip(),
            work_id=payload.work_id,
            work_title=work_title,
            request_id=payload.request_id,
            status="sent",
            created_at=now,
        )
        self.enquiries[enquiry_id] = (item, buyer_uid)
        return item

    def _hydrate_enquiry(self, enquiry: EnquiryOut) -> EnquiryOut:
        active_booking = next(
            (
                b
                for b in sorted(
                    self.bookings.values(),
                    key=lambda item: item.created_at or datetime.min.replace(tzinfo=timezone.utc),
                    reverse=True,
                )
                if b.enquiry_id == enquiry.id and b.status != "cancelled"
            ),
            None,
        )
        return enquiry.model_copy(update={"booking": active_booking})

    def list_enquiries_for_buyer(self, buyer_uid: str) -> list[EnquiryOut]:
        items = [self._hydrate_enquiry(e) for e, owner in self.enquiries.values() if owner == buyer_uid]
        return sorted(items, key=lambda e: e.created_at, reverse=True)

    def list_enquiries_for_maker(self, maker_id: str) -> list[EnquiryOut]:
        items = [self._hydrate_enquiry(e) for e, _ in self.enquiries.values() if e.maker_id == maker_id]
        return sorted(items, key=lambda e: e.created_at, reverse=True)

    def get_enquiry(self, enquiry_id: str) -> tuple[EnquiryOut, str] | None:
        found = self.enquiries.get(enquiry_id)
        if not found:
            return None
        enq, owner = found
        return self._hydrate_enquiry(enq), owner

    def reply_to_enquiry(self, enquiry_id: str, reply: EnquiryReplyCreate) -> EnquiryOut:
        existing, owner = self.enquiries[enquiry_id]
        if existing.status == "replied":
            raise ValueError("Enquiry has already been replied to.")
        updated = existing.model_copy(update={
            "status": "replied",
            "reply_text": reply.reply_text.strip(),
            "indicative_price_lkr": reply.indicative_price_lkr,
            "terms": reply.terms.strip(),
            "timing": reply.timing.strip(),
            "replied_at": datetime.now(timezone.utc),
        })
        self.enquiries[enquiry_id] = (updated, owner)
        return self._hydrate_enquiry(updated)

    def list_active_bookings(self, maker_id: str | None = None) -> list[BookingSpec]:
        active_statuses = {"accepted", "in_progress", "blocked"}
        rows = [
            b
            for b in self.bookings.values()
            if b.status in active_statuses and (maker_id is None or b.maker_id == maker_id)
        ]
        return sorted(rows, key=lambda b: (b.start_date, b.booking_id))

    def list_bookings_for_maker(self, maker_id: str) -> list[BookingSpec]:
        rows = [b for b in self.bookings.values() if b.maker_id == maker_id]
        return sorted(rows, key=lambda b: (b.start_date, b.booking_id))

    def create_maker_booking(self, maker_id: str, payload: BookingCreate) -> BookingSpec:
        if payload.offering_id:
            off = self.offerings.get(payload.offering_id)
            if off is None or off.maker_id != maker_id:
                raise ValueError("Referenced offering does not belong to this workshop.")
        booking = BookingSpec(
            booking_id=f"bk-{uuid.uuid4().hex[:10]}",
            maker_id=maker_id,
            offering_id=payload.offering_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            reserved_units=payload.reserved_units,
            status=payload.status,
            notes=payload.notes.strip(),
            created_at=datetime.now(timezone.utc),
        )
        self.bookings[booking.booking_id] = booking
        return booking

    def update_maker_booking(self, maker_id: str, booking_id: str, patch: BookingUpdate) -> BookingSpec:
        existing = self.bookings.get(booking_id)
        if existing is None or existing.maker_id != maker_id:
            raise LookupError("Booking not found.")
        next_start = patch.start_date if patch.start_date is not None else existing.start_date
        next_end = patch.end_date if patch.end_date is not None else existing.end_date
        if next_end < next_start:
            raise ValueError("end_date must be on or after start_date.")
        updated = existing.model_copy(update={
            "start_date": next_start,
            "end_date": next_end,
            "reserved_units": patch.reserved_units if patch.reserved_units is not None else existing.reserved_units,
            "status": patch.status if patch.status is not None else existing.status,
            "notes": patch.notes.strip() if patch.notes is not None else existing.notes,
        })
        self.bookings[booking_id] = updated
        return updated

    def accept_enquiry(self, enquiry_id: str, buyer_uid: str, payload: EnquiryAcceptCreate) -> BookingSpec:
        found = self.enquiries.get(enquiry_id)
        if not found:
            raise LookupError("Enquiry not found.")
        enquiry, owner = found
        if owner != buyer_uid:
            raise PermissionError("Only the buyer who sent this enquiry can accept it.")
        if enquiry.status != "replied":
            raise RuntimeError("Only replied enquiries can be accepted.")
        if any(b.enquiry_id == enquiry_id and b.status != "cancelled" for b in self.bookings.values()):
            raise RuntimeError("This enquiry already has an active project booking.")
        if payload.offering_id:
            off = self.offerings.get(payload.offering_id)
            if off is None or off.maker_id != enquiry.maker_id:
                raise ValueError("Referenced offering does not belong to recipient maker.")

        booking = BookingSpec(
            booking_id=f"bk-{uuid.uuid4().hex[:10]}",
            maker_id=enquiry.maker_id,
            offering_id=payload.offering_id,
            request_id=enquiry.request_id,
            enquiry_id=enquiry.id,
            buyer_uid=buyer_uid,
            start_date=payload.start_date,
            end_date=payload.end_date,
            reserved_units=payload.reserved_units,
            status="accepted",
            notes=payload.notes.strip(),
            created_at=datetime.now(timezone.utc),
        )
        self.bookings[booking.booking_id] = booking
        return booking

    def get_outcome_summary(self) -> OutcomeSummaryOut:
        runs = [(r.result, r.decision) for r in self.requests.values()]
        enquiries = [(e.maker_id, e.status) for e, _ in self.enquiries.values()]
        return _compute_outcome_summary(list(self.makers.values()), runs, enquiries)

    def get_exposure_counts(self) -> dict[str, int]:
        counts = {mid: 0 for mid in self.makers}
        for req in self.requests.values():
            for cand in req.result.candidates:
                if cand.maker_id in counts:
                    counts[cand.maker_id] += 1
        return counts


def _compute_outcome_summary(
    makers: list[MakerPublicOut],
    runs: list[tuple[RequestRunResult, DecisionType | None]],
    enquiries: list[tuple[str, str]],
) -> OutcomeSummaryOut:
    """Aggregate simulated plan outcomes and qualified workshop exposure."""
    exposure = {
        m.id: MakerExposureOut(
            maker_id=m.id,
            display_name=m.display_name,
            craft=m.craft,
        )
        for m in makers
    }
    feasible_count = 0
    needs_confirmation_count = 0
    infeasible_count = 0
    clarifying_count = 0
    quote_requested = 0
    approved = 0
    estimated_count = 0
    confirmed_count = 0

    for result, decision in runs:
        if result.assessment is None:
            clarifying_count += 1
        elif result.assessment.status == "feasible":
            feasible_count += 1
        elif result.assessment.status == "infeasible":
            infeasible_count += 1
        else:
            needs_confirmation_count += 1

        if result.assessment is not None:
            if result.assessment.is_estimated:
                estimated_count += 1
            else:
                confirmed_count += 1

        if decision == "quote_requested":
            quote_requested += 1
        elif decision == "approved":
            approved += 1

        for cand in result.candidates:
            if cand.maker_id in exposure:
                exposure[cand.maker_id].candidate_appearances += 1
        if result.assessment:
            for assignment in result.assessment.assignments:
                if assignment.maker_id in exposure:
                    exposure[assignment.maker_id].assigned_plans += 1

    enquiries_replied = 0
    for maker_id, status_val in enquiries:
        if status_val == "replied":
            enquiries_replied += 1
        if maker_id in exposure:
            exposure[maker_id].enquiries_received += 1

    return OutcomeSummaryOut(
        total_requests=len(runs),
        feasible_count=feasible_count,
        needs_confirmation_count=needs_confirmation_count,
        infeasible_count=infeasible_count,
        clarifying_count=clarifying_count,
        simulated_quote_requested=quote_requested,
        simulated_approved=approved,
        enquiries_sent=len(enquiries),
        enquiries_replied=enquiries_replied,
        estimated_count=estimated_count,
        confirmed_count=confirmed_count,
        maker_exposure=list(exposure.values()),
    )


class PostgresStore:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def get_account(self, uid: str) -> tuple[Role, str | None] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.role, m.id AS maker_id
                FROM accounts a
                LEFT JOIN makers m ON m.owner_uid = a.firebase_uid
                WHERE a.firebase_uid = %s
                """,
                (uid,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return row["role"], row["maker_id"]

    def _load_makers(self, conn: psycopg.Connection, maker_id: str | None = None) -> list[MakerPublicOut]:
        with conn.cursor() as cur:
            if maker_id:
                cur.execute(
                    """
                    SELECT id, display_name, craft, locality, services, bio, capabilities
                    FROM makers WHERE id = %s
                    """,
                    (maker_id,),
                )
            else:
                cur.execute(
                    """
                    SELECT id, display_name, craft, locality, services, bio, capabilities
                    FROM makers ORDER BY display_name, id
                    """
                )
            maker_rows = cur.fetchall()
            if not maker_rows:
                return []

            maker_ids = [r["id"] for r in maker_rows]
            cur.execute(
                """
                SELECT id, maker_id, kind, title, description
                FROM portfolio_items
                WHERE maker_id = ANY(%s)
                ORDER BY created_at ASC, id ASC
                """,
                (maker_ids,),
            )
            works_by_maker: dict[str, list[ShowcaseWorkOut]] = {mid: [] for mid in maker_ids}
            for w in cur.fetchall():
                works_by_maker[w["maker_id"]].append(
                    ShowcaseWorkOut(
                        id=w["id"],
                        maker_id=w["maker_id"],
                        kind=w["kind"],
                        title=w["title"] or w["id"],
                        description=w["description"],
                    )
                )

            cur.execute(
                """
                SELECT offering_id, maker_id, title, offering_kind, skill, material, unit,
                       daily_rate, available_units, booked_days, booked_units,
                       capacity_confirmed, lead_days_min, lead_days_max,
                       unit_price_lkr, est_note
                FROM maker_offerings
                WHERE maker_id = ANY(%s)
                ORDER BY created_at ASC, offering_id ASC
                """,
                (maker_ids,),
            )
            offerings_by_maker: dict[str, list[OfferingSpec]] = {mid: [] for mid in maker_ids}
            for o in cur.fetchall():
                offerings_by_maker[o["maker_id"]].append(OfferingSpec(**o))

            cur.execute(
                """
                SELECT maker_id, item_id, domain, skills, materials, keywords,
                       evidence_quotes, source_hash
                FROM portfolio_skill_tags
                WHERE maker_id = ANY(%s)
                ORDER BY item_id ASC
                """,
                (maker_ids,),
            )
            tags_by_maker: dict[str, list[IndexedTag]] = {mid: [] for mid in maker_ids}
            for t in cur.fetchall():
                tags_by_maker[t["maker_id"]].append(IndexedTag(**t))

            return [
                MakerPublicOut(
                    id=r["id"],
                    display_name=r["display_name"] or r["id"],
                    craft=r["craft"] or "",
                    locality=r["locality"] or "Colombo",
                    services=r["services"] or "",
                    bio=r["bio"] or "",
                    capabilities=MakerCapabilities.model_validate(r["capabilities"] or {}),
                    works=works_by_maker.get(r["id"], []),
                    offerings=offerings_by_maker.get(r["id"], []),
                    indexed_tags=tags_by_maker.get(r["id"], []),
                )
                for r in maker_rows
            ]

    def _reindex_maker_works_pg(self, conn: psycopg.Connection, maker_id: str, mode: str | None = None) -> None:
        loaded = self._load_makers(conn, maker_id=maker_id)
        if not loaded:
            return
        maker = loaded[0]
        existing_by_item = {t.item_id: t for t in maker.indexed_tags}
        context = _maker_context_text(maker, maker.offerings)
        active_mode = mode if mode is not None else get_settings().model_provider
        with conn.cursor() as cur:
            for work in maker.works:
                tag, changed = reindex_work_if_stale(
                    context,
                    work,
                    maker_id=maker_id,
                    existing_tag=existing_by_item.get(work.id),
                    mode=active_mode,
                )
                if not changed:
                    continue
                cur.execute(
                    """
                    INSERT INTO portfolio_skill_tags (
                        item_id, maker_id, domain, skills, materials, keywords,
                        evidence_quotes, source_hash, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now())
                    ON CONFLICT (item_id) DO UPDATE SET
                        maker_id = EXCLUDED.maker_id,
                        domain = EXCLUDED.domain,
                        skills = EXCLUDED.skills,
                        materials = EXCLUDED.materials,
                        keywords = EXCLUDED.keywords,
                        evidence_quotes = EXCLUDED.evidence_quotes,
                        source_hash = EXCLUDED.source_hash,
                        updated_at = now()
                    """,
                    (
                        tag.item_id,
                        tag.maker_id,
                        tag.domain,
                        tag.skills,
                        tag.materials,
                        tag.keywords,
                        tag.evidence_quotes,
                        tag.source_hash,
                    ),
                )

    def list_makers(self, query: str = "", work_kind: str = "All") -> list[MakerPublicOut]:
        with self._connect() as conn:
            return _filter_makers(self._load_makers(conn), query, work_kind)

    def get_maker(self, maker_id: str) -> MakerPublicOut | None:
        with self._connect() as conn:
            items = self._load_makers(conn, maker_id=maker_id)
            return items[0] if items else None

    def update_maker_profile(self, maker_id: str, patch: MakerProfileUpdate) -> MakerPublicOut:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE makers
                SET display_name = %s,
                    craft = COALESCE(NULLIF(%s, ''), craft),
                    locality = COALESCE(NULLIF(%s, ''), locality),
                    services = COALESCE(%s, services),
                    bio = COALESCE(NULLIF(%s, ''), bio),
                    updated_at = now()
                WHERE id = %s
                """,
                (
                    patch.display_name,
                    patch.craft or "",
                    patch.locality or "",
                    patch.services,
                    patch.bio or "",
                    maker_id,
                ),
            )
            self._reindex_maker_works_pg(conn, maker_id)
            conn.commit()
            return self._load_makers(conn, maker_id=maker_id)[0]

    def add_maker_work(self, maker_id: str, work: ShowcaseWorkCreate) -> ShowcaseWorkOut:
        work_id = f"work-{uuid.uuid4().hex[:12]}"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO portfolio_items (id, maker_id, kind, title, description)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, maker_id, kind, title, description
                """,
                (work_id, maker_id, work.kind, work.title.strip(), work.description.strip()),
            )
            row = cur.fetchone()
            self._reindex_maker_works_pg(conn, maker_id)
            conn.commit()
            return ShowcaseWorkOut(**row)

    def update_maker_work(self, maker_id: str, work_id: str, patch: ShowcaseWorkUpdate) -> ShowcaseWorkOut:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE portfolio_items
                SET kind = COALESCE(%s, kind),
                    title = COALESCE(NULLIF(%s, ''), title),
                    description = COALESCE(NULLIF(%s, ''), description)
                WHERE id = %s AND maker_id = %s
                RETURNING id, maker_id, kind, title, description
                """,
                (
                    patch.kind,
                    patch.title.strip() if patch.title is not None else None,
                    patch.description.strip() if patch.description is not None else None,
                    work_id,
                    maker_id,
                ),
            )
            row = cur.fetchone()
            if not row:
                conn.rollback()
                raise ValueError("Showcase work not found.")
            self._reindex_maker_works_pg(conn, maker_id)
            conn.commit()
            return ShowcaseWorkOut(**row)

    def list_maker_offerings(self, maker_id: str) -> list[OfferingSpec]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT offering_id, maker_id, title, offering_kind, skill, material, unit,
                       daily_rate, available_units, booked_days, booked_units,
                       capacity_confirmed, lead_days_min, lead_days_max,
                       unit_price_lkr, est_note
                FROM maker_offerings
                WHERE maker_id = %s
                ORDER BY created_at ASC, offering_id ASC
                """,
                (maker_id,),
            )
            return [OfferingSpec(**row) for row in cur.fetchall()]

    def create_maker_offering(self, maker_id: str, payload: OfferingCreate) -> OfferingSpec:
        offering_id = f"off-{uuid.uuid4().hex[:10]}"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO maker_offerings (
                    offering_id, maker_id, title, offering_kind, skill, material, unit,
                    daily_rate, available_units, booked_days, booked_units,
                    capacity_confirmed, lead_days_min, lead_days_max,
                    unit_price_lkr, est_note
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING offering_id, maker_id, title, offering_kind, skill, material, unit,
                          daily_rate, available_units, booked_days, booked_units,
                          capacity_confirmed, lead_days_min, lead_days_max,
                          unit_price_lkr, est_note
                """,
                (
                    offering_id,
                    maker_id,
                    payload.title.strip(),
                    payload.offering_kind,
                    payload.skill.strip(),
                    payload.material.strip() if payload.material else None,
                    payload.unit.strip(),
                    payload.daily_rate,
                    payload.available_units,
                    payload.booked_days,
                    payload.booked_units,
                    payload.capacity_confirmed,
                    payload.lead_days_min,
                    payload.lead_days_max,
                    payload.unit_price_lkr,
                    payload.est_note.strip() if payload.est_note else None,
                ),
            )
            row = cur.fetchone()
            self._reindex_maker_works_pg(conn, maker_id)
            conn.commit()
            return OfferingSpec(**row)

    def update_maker_offering(self, maker_id: str, offering_id: str, patch: OfferingUpdate) -> OfferingSpec:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE maker_offerings
                SET title = COALESCE(NULLIF(%s, ''), title),
                    offering_kind = COALESCE(%s, offering_kind),
                    skill = COALESCE(NULLIF(%s, ''), skill),
                    material = COALESCE(%s, material),
                    unit = COALESCE(NULLIF(%s, ''), unit),
                    daily_rate = COALESCE(%s, daily_rate),
                    available_units = COALESCE(%s, available_units),
                    booked_days = COALESCE(%s, booked_days),
                    booked_units = COALESCE(%s, booked_units),
                    capacity_confirmed = COALESCE(%s, capacity_confirmed),
                    lead_days_min = COALESCE(%s, lead_days_min),
                    lead_days_max = COALESCE(%s, lead_days_max),
                    unit_price_lkr = COALESCE(%s, unit_price_lkr),
                    est_note = COALESCE(%s, est_note)
                WHERE offering_id = %s AND maker_id = %s
                RETURNING offering_id, maker_id, title, offering_kind, skill, material, unit,
                          daily_rate, available_units, booked_days, booked_units,
                          capacity_confirmed, lead_days_min, lead_days_max,
                          unit_price_lkr, est_note
                """,
                (
                    patch.title.strip() if patch.title is not None else None,
                    patch.offering_kind,
                    patch.skill.strip() if patch.skill is not None else None,
                    patch.material.strip() if patch.material is not None else None,
                    patch.unit.strip() if patch.unit is not None else None,
                    patch.daily_rate,
                    patch.available_units,
                    patch.booked_days,
                    patch.booked_units,
                    patch.capacity_confirmed,
                    patch.lead_days_min,
                    patch.lead_days_max,
                    patch.unit_price_lkr,
                    patch.est_note.strip() if patch.est_note is not None else None,
                    offering_id,
                    maker_id,
                ),
            )
            row = cur.fetchone()
            if not row:
                conn.rollback()
                raise ValueError("Offering not found.")
            self._reindex_maker_works_pg(conn, maker_id)
            conn.commit()
            return OfferingSpec(**row)

    @staticmethod
    def _row_to_request(row: dict) -> RequestOut:
        parsed_result = RequestRunResult.model_validate(row["result"])
        if row.get("agent_messages") and not parsed_result.agent_messages:
            parsed_result = parsed_result.model_copy(
                update={"agent_messages": list(row["agent_messages"])}
            )
        return RequestOut(
            id=str(row["id"]),
            buyer_uid=row["buyer_uid"],
            brief=Brief.model_validate(row["brief"]),
            result=parsed_result,
            trace=list(row["trace"]),
            decision=row["decision"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_request(
        self,
        buyer_uid: str,
        brief: Brief,
        result: RequestRunResult,
        trace: list[str],
    ) -> RequestOut:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO requests (buyer_uid, brief)
                VALUES (%s, %s::jsonb)
                RETURNING id, created_at, updated_at
                """,
                (buyer_uid, brief.model_dump_json()),
            )
            req_row = cur.fetchone()
            cur.execute(
                """
                INSERT INTO runs (request_id, result, trace, agent_messages)
                VALUES (%s, %s::jsonb, %s::jsonb, %s::jsonb)
                RETURNING result, trace, decision, agent_messages
                """,
                (
                    req_row["id"],
                    result.model_dump_json(),
                    json.dumps(trace),
                    json.dumps(result.agent_messages),
                ),
            )
            run_row = cur.fetchone()
            conn.commit()
            return self._row_to_request({
                "id": req_row["id"],
                "buyer_uid": buyer_uid,
                "brief": brief.model_dump(),
                "result": run_row["result"],
                "trace": run_row["trace"],
                "decision": run_row["decision"],
                "agent_messages": run_row.get("agent_messages", []),
                "created_at": req_row["created_at"],
                "updated_at": req_row["updated_at"],
            })

    def get_request(self, request_id: str) -> RequestOut | None:
        try:
            req_uuid = uuid.UUID(request_id)
        except ValueError:
            return None
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.id, r.buyer_uid, r.brief, r.created_at, r.updated_at,
                       rn.result, rn.trace, rn.decision, rn.agent_messages
                FROM requests r
                JOIN LATERAL (
                    SELECT result, trace, decision, agent_messages
                    FROM runs
                    WHERE request_id = r.id
                    ORDER BY created_at DESC
                    LIMIT 1
                ) rn ON true
                WHERE r.id = %s
                """,
                (req_uuid,),
            )
            row = cur.fetchone()
            return self._row_to_request(row) if row else None

    def list_requests_for_buyer(self, buyer_uid: str) -> list[RequestOut]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.id, r.buyer_uid, r.brief, r.created_at, r.updated_at,
                       rn.result, rn.trace, rn.decision, rn.agent_messages
                FROM requests r
                JOIN LATERAL (
                    SELECT result, trace, decision, agent_messages
                    FROM runs
                    WHERE request_id = r.id
                    ORDER BY created_at DESC
                    LIMIT 1
                ) rn ON true
                WHERE r.buyer_uid = %s
                ORDER BY r.updated_at DESC
                """,
                (buyer_uid,),
            )
            return [self._row_to_request(row) for row in cur.fetchall()]

    def update_request_run(
        self,
        request_id: str,
        brief: Brief,
        result: RequestRunResult,
        trace: list[str],
    ) -> RequestOut:
        req_uuid = uuid.UUID(request_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE requests
                SET brief = %s::jsonb, updated_at = now()
                WHERE id = %s
                RETURNING buyer_uid, created_at, updated_at
                """,
                (brief.model_dump_json(), req_uuid),
            )
            req_row = cur.fetchone()
            cur.execute(
                """
                INSERT INTO runs (request_id, result, trace, agent_messages)
                VALUES (%s, %s::jsonb, %s::jsonb, %s::jsonb)
                RETURNING result, trace, decision, agent_messages
                """,
                (
                    req_uuid,
                    result.model_dump_json(),
                    json.dumps(trace),
                    json.dumps(result.agent_messages),
                ),
            )
            run_row = cur.fetchone()
            conn.commit()
            return self._row_to_request({
                "id": req_uuid,
                "buyer_uid": req_row["buyer_uid"],
                "brief": brief.model_dump(),
                "result": run_row["result"],
                "trace": run_row["trace"],
                "decision": run_row["decision"],
                "agent_messages": run_row.get("agent_messages", []),
                "created_at": req_row["created_at"],
                "updated_at": req_row["updated_at"],
            })

    def set_request_decision(self, request_id: str, decision: DecisionType) -> RequestOut:
        req_uuid = uuid.UUID(request_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE runs
                SET decision = %s
                WHERE id = (
                    SELECT id FROM runs WHERE request_id = %s ORDER BY created_at DESC LIMIT 1
                )
                """,
                (decision, req_uuid),
            )
            cur.execute("UPDATE requests SET updated_at = now() WHERE id = %s", (req_uuid,))
            conn.commit()
        return self.get_request(request_id)  # type: ignore[return-value]

    @staticmethod
    def _row_to_booking(row: dict) -> BookingSpec:
        return BookingSpec(
            booking_id=row["booking_id"],
            maker_id=row["maker_id"],
            offering_id=row["offering_id"],
            request_id=str(row["request_id"]) if row.get("request_id") else None,
            enquiry_id=str(row["enquiry_id"]) if row.get("enquiry_id") else None,
            buyer_uid=row.get("buyer_uid"),
            start_date=row["start_date"],
            end_date=row["end_date"],
            reserved_units=row["reserved_units"],
            status=row["status"],
            notes=row.get("notes") or "",
            created_at=row.get("created_at"),
        )

    @staticmethod
    def _row_to_enquiry(row: dict) -> EnquiryOut:
        booking = None
        if row.get("bk_booking_id"):
            booking = BookingSpec(
                booking_id=row["bk_booking_id"],
                maker_id=row["maker_id"],
                offering_id=row.get("bk_offering_id"),
                request_id=str(row["request_id"]) if row.get("request_id") else None,
                enquiry_id=str(row["id"]),
                buyer_uid=row.get("buyer_uid"),
                start_date=row["bk_start_date"],
                end_date=row["bk_end_date"],
                reserved_units=row.get("bk_reserved_units") or 0,
                status=row["bk_status"],
                notes=row.get("bk_notes") or "",
                created_at=row.get("bk_created_at"),
            )
        return EnquiryOut(
            id=str(row["id"]),
            maker_id=row["maker_id"],
            maker_name=row["maker_name"],
            sender_label=f"Buyer · {str(row['buyer_uid'])[:12]}",
            kind=row["kind"],
            idea=row["idea"],
            work_id=row["work_id"],
            work_title=row["work_title"],
            request_id=str(row["request_id"]) if row["request_id"] else None,
            status=row["status"],
            reply_text=row["reply_text"] or "",
            indicative_price_lkr=row["indicative_price_lkr"],
            terms=row["terms"] or "",
            timing=row["timing"] or "",
            created_at=row["created_at"],
            replied_at=row["replied_at"],
            booking=booking,
        )

    def create_enquiry(self, buyer_uid: str, payload: EnquiryCreate) -> EnquiryOut:
        with self._connect() as conn, conn.cursor() as cur:
            if payload.work_id:
                cur.execute(
                    "SELECT id FROM portfolio_items WHERE id = %s AND maker_id = %s",
                    (payload.work_id, payload.maker_id),
                )
                if not cur.fetchone():
                    raise ValueError("Referenced work does not belong to recipient maker.")
            req_uuid = None
            if payload.request_id:
                try:
                    req_uuid = uuid.UUID(payload.request_id)
                except ValueError as exc:
                    raise ValueError("Invalid request ID.") from exc
                cur.execute(
                    "SELECT id FROM requests WHERE id = %s AND buyer_uid = %s",
                    (req_uuid, buyer_uid),
                )
                if not cur.fetchone():
                    raise ValueError("Referenced request does not belong to buyer.")

            cur.execute(
                """
                INSERT INTO enquiries (buyer_uid, maker_id, kind, idea, work_id, request_id)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (buyer_uid, payload.maker_id, payload.kind, payload.idea.strip(), payload.work_id, req_uuid),
            )
            enquiry_id = cur.fetchone()["id"]
            conn.commit()
            return self.get_enquiry(str(enquiry_id))[0]  # type: ignore[index]

    def _select_enquiries(self, where_sql: str, param: object) -> list[EnquiryOut]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT e.*, m.display_name AS maker_name, p.title AS work_title,
                       bk.booking_id AS bk_booking_id, bk.offering_id AS bk_offering_id,
                       bk.start_date AS bk_start_date, bk.end_date AS bk_end_date,
                       bk.reserved_units AS bk_reserved_units, bk.status AS bk_status,
                       bk.notes AS bk_notes, bk.created_at AS bk_created_at
                FROM enquiries e
                JOIN makers m ON m.id = e.maker_id
                LEFT JOIN portfolio_items p ON p.id = e.work_id
                LEFT JOIN LATERAL (
                    SELECT booking_id, offering_id, start_date, end_date, reserved_units, status, notes, created_at
                    FROM project_bookings
                    WHERE enquiry_id = e.id AND status <> 'cancelled'
                    ORDER BY created_at DESC
                    LIMIT 1
                ) bk ON true
                WHERE {where_sql}
                ORDER BY e.created_at DESC
                """,
                (param,),
            )
            return [self._row_to_enquiry(r) for r in cur.fetchall()]

    def list_enquiries_for_buyer(self, buyer_uid: str) -> list[EnquiryOut]:
        return self._select_enquiries("e.buyer_uid = %s", buyer_uid)

    def list_enquiries_for_maker(self, maker_id: str) -> list[EnquiryOut]:
        return self._select_enquiries("e.maker_id = %s", maker_id)

    def get_enquiry(self, enquiry_id: str) -> tuple[EnquiryOut, str] | None:
        try:
            enq_uuid = uuid.UUID(enquiry_id)
        except ValueError:
            return None
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.*, m.display_name AS maker_name, p.title AS work_title,
                       bk.booking_id AS bk_booking_id, bk.offering_id AS bk_offering_id,
                       bk.start_date AS bk_start_date, bk.end_date AS bk_end_date,
                       bk.reserved_units AS bk_reserved_units, bk.status AS bk_status,
                       bk.notes AS bk_notes, bk.created_at AS bk_created_at
                FROM enquiries e
                JOIN makers m ON m.id = e.maker_id
                LEFT JOIN portfolio_items p ON p.id = e.work_id
                LEFT JOIN LATERAL (
                    SELECT booking_id, offering_id, start_date, end_date, reserved_units, status, notes, created_at
                    FROM project_bookings
                    WHERE enquiry_id = e.id AND status <> 'cancelled'
                    ORDER BY created_at DESC
                    LIMIT 1
                ) bk ON true
                WHERE e.id = %s
                """,
                (enq_uuid,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return self._row_to_enquiry(row), row["buyer_uid"]

    def reply_to_enquiry(self, enquiry_id: str, reply: EnquiryReplyCreate) -> EnquiryOut:
        enq_uuid = uuid.UUID(enquiry_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE enquiries
                SET status = 'replied',
                    reply_text = %s,
                    indicative_price_lkr = %s,
                    terms = %s,
                    timing = %s,
                    replied_at = now()
                WHERE id = %s AND status = 'sent'
                RETURNING id
                """,
                (
                    reply.reply_text.strip(),
                    reply.indicative_price_lkr,
                    reply.terms.strip(),
                    reply.timing.strip(),
                    enq_uuid,
                ),
            )
            updated = cur.fetchone()
            if not updated:
                conn.rollback()
                raise ValueError("Enquiry has already been replied to or does not exist.")
            conn.commit()
        return self.get_enquiry(enquiry_id)[0]  # type: ignore[index]

    def list_active_bookings(self, maker_id: str | None = None) -> list[BookingSpec]:
        with self._connect() as conn, conn.cursor() as cur:
            if maker_id:
                cur.execute(
                    """
                    SELECT booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                           start_date, end_date, reserved_units, status, notes, created_at
                    FROM project_bookings
                    WHERE maker_id = %s AND status IN ('accepted', 'in_progress', 'blocked')
                    ORDER BY start_date ASC, created_at ASC
                    """,
                    (maker_id,),
                )
            else:
                cur.execute(
                    """
                    SELECT booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                           start_date, end_date, reserved_units, status, notes, created_at
                    FROM project_bookings
                    WHERE status IN ('accepted', 'in_progress', 'blocked')
                    ORDER BY start_date ASC, created_at ASC
                    """
                )
            return [self._row_to_booking(row) for row in cur.fetchall()]

    def list_bookings_for_maker(self, maker_id: str) -> list[BookingSpec]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                       start_date, end_date, reserved_units, status, notes, created_at
                FROM project_bookings
                WHERE maker_id = %s
                ORDER BY start_date ASC, created_at ASC
                """,
                (maker_id,),
            )
            return [self._row_to_booking(row) for row in cur.fetchall()]

    def create_maker_booking(self, maker_id: str, payload: BookingCreate) -> BookingSpec:
        booking_id = f"bk-{uuid.uuid4().hex[:10]}"
        with self._connect() as conn, conn.cursor() as cur:
            if payload.offering_id:
                cur.execute(
                    "SELECT offering_id FROM maker_offerings WHERE offering_id = %s AND maker_id = %s",
                    (payload.offering_id, maker_id),
                )
                if not cur.fetchone():
                    raise ValueError("Referenced offering does not belong to this workshop.")
            cur.execute(
                """
                INSERT INTO project_bookings (
                    booking_id, maker_id, offering_id, start_date, end_date,
                    reserved_units, status, notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                          start_date, end_date, reserved_units, status, notes, created_at
                """,
                (
                    booking_id,
                    maker_id,
                    payload.offering_id,
                    payload.start_date,
                    payload.end_date,
                    payload.reserved_units,
                    payload.status,
                    payload.notes.strip(),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return self._row_to_booking(row)

    def update_maker_booking(self, maker_id: str, booking_id: str, patch: BookingUpdate) -> BookingSpec:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                       start_date, end_date, reserved_units, status, notes, created_at
                FROM project_bookings
                WHERE booking_id = %s AND maker_id = %s
                """,
                (booking_id, maker_id),
            )
            existing = cur.fetchone()
            if not existing:
                raise LookupError("Booking not found.")
            next_start = patch.start_date if patch.start_date is not None else existing["start_date"]
            next_end = patch.end_date if patch.end_date is not None else existing["end_date"]
            if next_end < next_start:
                raise ValueError("end_date must be on or after start_date.")
            cur.execute(
                """
                UPDATE project_bookings
                SET start_date = %s,
                    end_date = %s,
                    reserved_units = COALESCE(%s, reserved_units),
                    status = COALESCE(%s, status),
                    notes = COALESCE(%s, notes)
                WHERE booking_id = %s AND maker_id = %s
                RETURNING booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                          start_date, end_date, reserved_units, status, notes, created_at
                """,
                (
                    next_start,
                    next_end,
                    patch.reserved_units,
                    patch.status,
                    patch.notes.strip() if patch.notes is not None else None,
                    booking_id,
                    maker_id,
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return self._row_to_booking(row)

    def accept_enquiry(self, enquiry_id: str, buyer_uid: str, payload: EnquiryAcceptCreate) -> BookingSpec:
        try:
            enq_uuid = uuid.UUID(enquiry_id)
        except ValueError as exc:
            raise LookupError("Enquiry not found.") from exc
        booking_id = f"bk-{uuid.uuid4().hex[:10]}"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, buyer_uid, maker_id, request_id, status FROM enquiries WHERE id = %s",
                (enq_uuid,),
            )
            enq = cur.fetchone()
            if not enq:
                raise LookupError("Enquiry not found.")
            if enq["buyer_uid"] != buyer_uid:
                raise PermissionError("Only the buyer who sent this enquiry can accept it.")
            if enq["status"] != "replied":
                raise RuntimeError("Only replied enquiries can be accepted.")
            cur.execute(
                "SELECT booking_id FROM project_bookings WHERE enquiry_id = %s AND status <> 'cancelled' LIMIT 1",
                (enq_uuid,),
            )
            if cur.fetchone():
                raise RuntimeError("This enquiry already has an active project booking.")
            if payload.offering_id:
                cur.execute(
                    "SELECT offering_id FROM maker_offerings WHERE offering_id = %s AND maker_id = %s",
                    (payload.offering_id, enq["maker_id"]),
                )
                if not cur.fetchone():
                    raise ValueError("Referenced offering does not belong to recipient maker.")
            cur.execute(
                """
                INSERT INTO project_bookings (
                    booking_id, maker_id, offering_id, request_id, enquiry_id,
                    buyer_uid, start_date, end_date, reserved_units, status, notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'accepted', %s)
                RETURNING booking_id, maker_id, offering_id, request_id, enquiry_id, buyer_uid,
                          start_date, end_date, reserved_units, status, notes, created_at
                """,
                (
                    booking_id,
                    enq["maker_id"],
                    payload.offering_id,
                    enq["request_id"],
                    enq_uuid,
                    buyer_uid,
                    payload.start_date,
                    payload.end_date,
                    payload.reserved_units,
                    payload.notes.strip(),
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return self._row_to_booking(row)

    def get_outcome_summary(self) -> OutcomeSummaryOut:
        makers = self.list_makers()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT rn.result, rn.decision
                FROM requests r
                JOIN LATERAL (
                    SELECT result, decision
                    FROM runs
                    WHERE request_id = r.id
                    ORDER BY created_at DESC
                    LIMIT 1
                ) rn ON true
                """
            )
            runs = [
                (RequestRunResult.model_validate(row["result"]), row["decision"])
                for row in cur.fetchall()
            ]
            cur.execute("SELECT maker_id, status FROM enquiries")
            enquiries = [(row["maker_id"], row["status"]) for row in cur.fetchall()]
        return _compute_outcome_summary(makers, runs, enquiries)

    def get_exposure_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM makers")
            for row in cur.fetchall():
                counts[row["id"]] = 0
            cur.execute(
                """
                SELECT rn.result
                FROM requests r
                JOIN LATERAL (
                    SELECT result
                    FROM runs
                    WHERE request_id = r.id
                    ORDER BY created_at DESC
                    LIMIT 1
                ) rn ON true
                """
            )
            for row in cur.fetchall():
                res = RequestRunResult.model_validate(row["result"])
                for cand in res.candidates:
                    if cand.maker_id in counts:
                        counts[cand.maker_id] += 1
        return counts


_memory_store = MemoryStore()
_postgres_store: PostgresStore | None = None


def get_store() -> MarketplaceStore:
    global _postgres_store
    settings = get_settings()
    if settings.postgres_enabled:
        if _postgres_store is None:
            _postgres_store = PostgresStore(settings.database_url)
        return _postgres_store
    return _memory_store
