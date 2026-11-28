"""Synthetic pilot maker catalogue for cafe, textile, and craft scenarios.

All entries are explicitly marked synthetic and retain stable maker and
portfolio work IDs aligned with project/contracts/example.json and
project/db/seed_catalogue.sql. Missing prices, capacities, lead times, and
reviews remain None rather than fabricated.
"""
import re
from typing import Literal
from pydantic import BaseModel, Field

from project.contracts.models import Maker
from project.discovery.skills import RULES


class PortfolioWork(BaseModel):
    id: str
    kind: Literal["Product", "Project"]
    title: str
    description: str


class CatalogueEntry(BaseModel):
    synthetic: Literal[True] = True
    category: Literal[
        "Clothing and sewing",
        "Woodwork and sawing",
        "Sculpting",
        "Ornament making",
        "Arts and crafts",
        "Wall art and painting",
    ]
    maker_id: str
    display_name: str
    craft: str
    locality: str
    distance_km: float = Field(ge=0)
    bio: str
    skill: str
    material: str | None = None
    available_units: int | None = Field(default=None, ge=0)
    unit: str
    lead_days: int | None = Field(default=None, ge=0)
    unit_price_lkr: int | None = Field(default=None, ge=0)
    rating: float | None = Field(default=None, ge=0, le=5)
    review_count: int = Field(default=0, ge=0)
    exposure_count: int = Field(default=0, ge=0)
    works: list[PortfolioWork] = Field(min_length=1)


PILOT_CATALOGUE: list[CatalogueEntry] = [
    # --- Cafe & multi-craft commission profiles ---
    CatalogueEntry(
        category="Woodwork and sawing",
        maker_id="wood",
        display_name="Kotte Wood Studio",
        craft="Woodwork",
        locality="Kotte",
        distance_km=6.5,
        bio="Small timber displays and fitted shelving for shops and cafés.",
        skill="Woodwork",
        material="wood",
        available_units=8,
        unit="piece",
        lead_days=10,
        unit_price_lkr=15000,
        rating=4.7,
        review_count=12,
        exposure_count=9,
        works=[
            PortfolioWork(
                id="rail",
                kind="Product",
                title="Oak display rail",
                description="A slim wooden rail with pegs for rotating prints.",
            ),
            PortfolioWork(
                id="shelf",
                kind="Project",
                title="Café wall shelving",
                description="Made-to-measure shelves for a narrow café wall.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Wall art and painting",
        maker_id="paint",
        display_name="Brush House",
        craft="Painting",
        locality="Colombo 05",
        distance_km=3.2,
        bio="Hand-painted signs, illustrated panels and wall art.",
        skill="Painting",
        material="acrylic",
        available_units=5,
        unit="piece",
        lead_days=7,
        unit_price_lkr=14000,
        rating=4.8,
        review_count=15,
        exposure_count=11,
        works=[
            PortfolioWork(
                id="sign",
                kind="Product",
                title="Painted menu board",
                description="Hand lettering and a painted finish on a wooden board.",
            ),
            PortfolioWork(
                id="mural",
                kind="Project",
                title="Botanical wall mural",
                description="A plant illustration scaled to a café entrance.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Sculpting",
        maker_id="forge",
        display_name="Kelani Metal Studio",
        craft="Metalwork",
        locality="Kelaniya",
        distance_km=9.0,
        bio="Custom mounts and display frames.",
        skill="Metalwork",
        material="steel",
        available_units=10,
        unit="piece",
        lead_days=10,
        unit_price_lkr=18000,
        rating=4.5,
        review_count=7,
        exposure_count=4,
        works=[
            PortfolioWork(
                id="frame",
                kind="Project",
                title="Steel display frame",
                description="Welded steel supports for a freestanding exhibition piece.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Sculpting",
        maker_id="cast",
        display_name="Form Studio",
        craft="Sculpture",
        locality="Dehiwala",
        distance_km=7.4,
        bio="Small decorative objects and commissioned figures.",
        skill="Resin casting",
        material="epoxy resin",
        available_units=6,
        unit="piece",
        lead_days=14,
        unit_price_lkr=22000,
        rating=4.6,
        review_count=5,
        exposure_count=3,
        works=[
            PortfolioWork(
                id="inlay",
                kind="Project",
                title="Translucent river inlay",
                description="Cast pigmented epoxy resin into a carved channel for a commissioned sculpture.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Woodwork and sawing",
        maker_id="wood-display",
        display_name="Dehiwala Timber Works",
        craft="Woodwork",
        locality="Dehiwala",
        distance_km=8.1,
        bio="Cut mahogany display stands and modular counter risers for cafés.",
        skill="Woodwork",
        material="wood",
        available_units=25,
        unit="stand",
        lead_days=11,
        unit_price_lkr=2400,
        rating=None,
        review_count=0,
        exposure_count=1,
        works=[
            PortfolioWork(
                id="timber-stand",
                kind="Product",
                title="Cut wooden display stands",
                description="Precision woodwork stands cut from seasoned timber for bakery counters.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Arts and crafts",
        maker_id="cafe-clay",
        display_name="Nawala Clay & Signworks",
        craft="Painting",
        locality="Nawala",
        distance_km=5.4,
        bio="Hand-painted ceramic accent tiles and bespoke café wall plaques.",
        skill="Painting",
        material="ceramic",
        available_units=40,
        unit="tile",
        lead_days=12,
        unit_price_lkr=950,
        rating=4.4,
        review_count=3,
        exposure_count=1,
        works=[
            PortfolioWork(
                id="clay-tiles",
                kind="Project",
                title="Hand-painted café wall tiles",
                description="Botanical painted wall art tiles fired for indoor café installations.",
            ),
        ],
    ),
    # --- Textile & sewing batch profiles ---
    CatalogueEntry(
        category="Clothing and sewing",
        maker_id="maker-x",
        display_name="Loom Lane",
        craft="Sewing",
        locality="Nugegoda",
        distance_km=5.8,
        bio="Cotton bags and aprons made in small batches.",
        skill="sewing",
        material="cotton",
        available_units=120,
        unit="bag",
        lead_days=12,
        unit_price_lkr=650,
        rating=4.8,
        review_count=18,
        exposure_count=12,
        works=[
            PortfolioWork(
                id="sample-x",
                kind="Product",
                title="Cotton tote bag",
                description="Reinforced handles and plain cotton fabric.",
            ),
            PortfolioWork(
                id="batch",
                kind="Project",
                title="Market tote batch",
                description="A repeat sewn run of cotton bags with stitched seams for a weekend market.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Clothing and sewing",
        maker_id="maker-y",
        display_name="Taprobane Stitch",
        craft="Sewing",
        locality="Maharagama",
        distance_km=10.2,
        bio="Overflow and batch sewing for plain cotton shopping bags and market totes.",
        skill="sewing",
        material="cotton",
        available_units=80,
        unit="bag",
        lead_days=14,
        unit_price_lkr=700,
        rating=4.6,
        review_count=6,
        exposure_count=2,
        works=[
            PortfolioWork(
                id="sample-y",
                kind="Product",
                title="Plain cotton shopping bags",
                description="Clean stitched cotton shopping bags ready for medium batch runs.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Clothing and sewing",
        maker_id="textile-apron",
        display_name="Wellawatte Stitch Co.",
        craft="Sewing",
        locality="Colombo 06",
        distance_km=4.5,
        bio="Heavyweight stitched canvas aprons and café staff uniforms.",
        skill="sewing",
        material="canvas",
        available_units=45,
        unit="apron",
        lead_days=9,
        unit_price_lkr=1850,
        rating=None,
        review_count=0,
        exposure_count=1,
        works=[
            PortfolioWork(
                id="apron-canvas",
                kind="Product",
                title="Barista canvas apron",
                description="Double-stitched canvas apron with reinforced pocket seams.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Clothing and sewing",
        maker_id="textile-unconfirmed",
        display_name="Moratuwa Tailors",
        craft="Sewing",
        locality="Moratuwa",
        distance_km=14.0,
        bio="Custom cotton pouches and sewn event packaging.",
        skill="sewing",
        material="cotton",
        available_units=None,
        unit="bag",
        lead_days=None,
        unit_price_lkr=None,
        rating=None,
        review_count=0,
        exposure_count=0,
        works=[
            PortfolioWork(
                id="cotton-drawstring",
                kind="Project",
                title="Cotton drawstring pouches",
                description="Sewn unbleached cotton pouches for boutique retail packaging.",
            ),
        ],
    ),
    # --- Ornament & arts/crafts profiles ---
    CatalogueEntry(
        category="Ornament making",
        maker_id="ornament-brass",
        display_name="Pettah Brass Craft",
        craft="Metalwork",
        locality="Colombo 11",
        distance_km=3.9,
        bio="Handmade forged brass event ornaments and commemorative tags.",
        skill="Metalwork",
        material="brass",
        available_units=60,
        unit="piece",
        lead_days=10,
        unit_price_lkr=1100,
        rating=4.5,
        review_count=4,
        exposure_count=2,
        works=[
            PortfolioWork(
                id="brass-ornament",
                kind="Product",
                title="Forged brass event ornament",
                description="Hand-forged brass medallion finished for corporate gifting.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Arts and crafts",
        maker_id="craft-gift",
        display_name="Borella Paper & Brush",
        craft="Arts and crafts",
        locality="Colombo 08",
        distance_km=4.1,
        bio="Hand-painted gift boxes and botanical illustrations on wood.",
        skill="Painting",
        material="wood",
        available_units=30,
        unit="piece",
        lead_days=8,
        unit_price_lkr=1600,
        rating=4.7,
        review_count=8,
        exposure_count=3,
        works=[
            PortfolioWork(
                id="painted-gift",
                kind="Product",
                title="Hand-painted wooden keepsake box",
                description="Small wooden gift box with hand-painted floral motif.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Sculpting",
        maker_id="metal-ornament",
        display_name="Kandy Road Metalcraft",
        craft="Metalwork",
        locality="Kadawatha",
        distance_km=12.5,
        bio="Custom welded steel frames and architectural metalwork arches.",
        skill="Metalwork",
        material="steel",
        available_units=15,
        unit="piece",
        lead_days=12,
        unit_price_lkr=16500,
        rating=None,
        review_count=0,
        exposure_count=1,
        works=[
            PortfolioWork(
                id="steel-arch",
                kind="Project",
                title="Welded steel garden arch",
                description="Custom welded metal fabrication for indoor and patio installations.",
            ),
        ],
    ),
    CatalogueEntry(
        category="Clothing and sewing",
        maker_id="textile-linen",
        display_name="Mount Lavinia Looms",
        craft="Sewing",
        locality="Mount Lavinia",
        distance_km=9.6,
        bio="Small-batch sewing of plain cotton totes and shopping bags.",
        skill="sewing",
        material="cotton",
        available_units=90,
        unit="bag",
        lead_days=13,
        unit_price_lkr=680,
        rating=4.5,
        review_count=4,
        exposure_count=1,
        works=[
            PortfolioWork(
                id="linen-tote",
                kind="Product",
                title="Sewn cotton market tote",
                description="Small-batch sewing of sturdy cotton totes with reinforced handles.",
            ),
        ],
    ),
]


def load_pilot_catalogue() -> list[CatalogueEntry]:
    """Return copies of the synthetic pilot catalogue entries."""
    return [entry.model_copy(deep=True) for entry in PILOT_CATALOGUE]


def to_contract_makers(entries: list[CatalogueEntry] | None = None) -> list[Maker]:
    """Convert catalogue entries to shared contract Maker records."""
    source = entries if entries is not None else PILOT_CATALOGUE
    return [
        Maker(
            maker_id=e.maker_id,
            skill=e.skill,
            material=e.material,
            evidence_id=e.works[0].id,
            sample=e.works[0].title,
            available_units=e.available_units,
            unit=e.unit,
            lead_days=e.lead_days,
            unit_price_lkr=e.unit_price_lkr,
        )
        for e in source
    ]


def index_tags(entries: list[CatalogueEntry] | None = None) -> dict[str, dict[str, list[str]]]:
    """Derive deterministic skill tags per workshop and portfolio work ID."""
    source = entries if entries is not None else PILOT_CATALOGUE
    indexed: dict[str, dict[str, list[str]]] = {}
    for entry in source:
        bio_text = f"{entry.craft}. {entry.bio}"
        work_tags: dict[str, list[str]] = {
            "_profile": [
                skill for skill, _, _, pattern in RULES if re.search(pattern, bio_text, re.I)
            ]
        }
        for work in entry.works:
            work_text = f"{work.title}. {work.description}"
            work_tags[work.id] = [
                skill for skill, _, _, pattern in RULES if re.search(pattern, work_text, re.I)
            ]
        indexed[entry.maker_id] = work_tags
    return indexed


class CatalogueAudit(BaseModel):
    total_makers: int
    total_works: int
    indexed_works: int
    unindexed_works: list[str]
    missing_facts_by_maker: dict[str, list[str]]
    categories_covered: list[str]


def audit_catalogue(entries: list[CatalogueEntry] | None = None) -> CatalogueAudit:
    """Verify every synthetic profile's portfolio citations and list missing facts."""
    source = entries if entries is not None else PILOT_CATALOGUE
    tags = index_tags(source)
    total_works = 0
    indexed_works = 0
    unindexed: list[str] = []
    missing_facts: dict[str, list[str]] = {}
    categories = sorted({e.category for e in source})

    for entry in source:
        missing: list[str] = []
        if entry.material is None:
            missing.append("material compatibility")
        if entry.available_units is None:
            missing.append("available capacity")
        if entry.unit_price_lkr is None:
            missing.append("indicative unit price")
        if entry.lead_days is None:
            missing.append("lead time")
        if entry.rating is None or entry.review_count == 0:
            missing.append("confirmed reviews")
        if missing:
            missing_facts[entry.maker_id] = missing

        maker_tags = tags.get(entry.maker_id, {})
        for work in entry.works:
            total_works += 1
            if maker_tags.get(work.id):
                indexed_works += 1
            else:
                unindexed.append(f"{entry.maker_id}:{work.id}")

    return CatalogueAudit(
        total_makers=len(source),
        total_works=total_works,
        indexed_works=indexed_works,
        unindexed_works=unindexed,
        missing_facts_by_maker=missing_facts,
        categories_covered=categories,
    )
