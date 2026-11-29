"""Multi-pathway brief decomposition, exclusion filtering, and portfolio-history alignment."""
from __future__ import annotations

from dataclasses import dataclass
import re

from project.contracts.models import Brief, IndexedTag
from project.discovery.skills import Task

_EXCLUSION_REGEX = re.compile(
    r"\b(?:no|without|exclude|excluded|avoid|skip|not)\s+"
    r"(epoxy\s+resin|resin\s+casting|resin|epoxy|acrylic|woodwork(?:ing)?|wooden|wood|"
    r"metalwork|metal|steel|brass|ceramic|clay|painting|paint|sewing|cotton|canvas)\b",
    re.I,
)

_EXCLUSION_SYNONYMS: dict[str, set[str]] = {
    "resin": {"resin", "epoxy", "epoxy resin", "resin casting"},
    "epoxy": {"resin", "epoxy", "epoxy resin", "resin casting"},
    "epoxy resin": {"resin", "epoxy", "epoxy resin", "resin casting"},
    "resin casting": {"resin", "epoxy", "epoxy resin", "resin casting"},
    "wood": {"wood", "wooden", "woodwork", "woodworking", "timber", "oak", "mahogany", "teak"},
    "wooden": {"wood", "wooden", "woodwork", "woodworking", "timber", "oak", "mahogany"},
    "woodwork": {"woodwork", "woodworking", "wood"},
    "woodworking": {"woodwork", "woodworking", "wood"},
    "metal": {"metal", "metalwork", "metal fabrication", "steel", "brass"},
    "metalwork": {"metal", "metalwork", "metal fabrication"},
    "steel": {"steel"},
    "brass": {"brass"},
    "acrylic": {"acrylic", "acrylic fabrication", "perspex", "plexi"},
    "ceramic": {"ceramic", "clay"},
    "clay": {"ceramic", "clay"},
    "paint": {"paint", "painting", "mural"},
    "painting": {"paint", "painting", "mural"},
    "sewing": {"sewing", "stitching"},
    "cotton": {"cotton"},
    "canvas": {"canvas"},
}

_AWARD_INTENT_RE = re.compile(r"\b(?:award|awards|trophy|trophies|plaque|plaques|medallion|medallions|shiny)\b", re.I)

_DOMAIN_QUERY_PATTERNS: list[tuple[str, str]] = [
    ("awards", r"\b(?:award|trophy|trophies|plaque|medallion|commemorative|shiny)\b"),
    ("textile", r"\b(?:tote|bag|bags|apron|pouch|cotton|canvas|sewing|stitch)\b"),
    ("cafe_decor", r"\b(?:caf[eé]|menu|mural|shelv|counter|riser|tile|tiles|display)\b"),
    ("resin_sculpture", r"\b(?:resin|epoxy|inlay|sculpt)\b"),
    ("gifting", r"\b(?:gift|keepsake|box|ornament)\b"),
    ("metalwork", r"\b(?:steel|welded|metalwork|arch|forged|brass)\b"),
    ("woodwork", r"\b(?:woodwork|oak|mahogany|timber|carved)\b"),
]

_TOKEN_EXPANSIONS: dict[str, set[str]] = {
    "award": {"award", "awards", "trophy", "trophies", "plaque", "medallion", "commemorative"},
    "awards": {"award", "awards", "trophy", "trophies", "plaque", "medallion", "commemorative"},
    "trophy": {"award", "awards", "trophy", "trophies", "plaque", "medallion", "commemorative"},
    "trophies": {"award", "awards", "trophy", "trophies", "plaque", "medallion", "commemorative"},
    "plaque": {"award", "plaque", "trophy", "medallion", "commemorative"},
    "shiny": {"shiny", "polished", "metallic", "gloss", "brass", "acrylic", "chrome", "mirror"},
    "cafe": {"cafe", "café", "wall", "menu", "mural", "shelving", "shelf", "display", "counter", "tile"},
    "café": {"cafe", "café", "wall", "menu", "mural", "shelving", "shelf", "display", "counter", "tile"},
    "display": {"display", "stand", "rail", "shelf", "shelving", "frame", "riser"},
    "tote": {"tote", "totes", "bag", "bags", "shopping", "cotton", "pouch"},
    "bag": {"bag", "bags", "tote", "totes", "shopping", "pouch"},
    "bags": {"bag", "bags", "tote", "totes", "shopping", "pouch"},
}

_QUERY_STOPWORDS = frozenset({
    "want", "need", "custom", "made", "for", "with", "and", "the", "that", "this",
    "have", "from", "into", "some", "make", "piece", "pieces",
})


@dataclass(frozen=True)
class PathwayTemplate:
    pathway_id: str
    label: str
    material: str | None
    required_skills: tuple[str, ...]


def extract_exclusions(idea: str) -> tuple[list[str], set[str]]:
    """Return human-readable exclusions (e.g. 'no resin') and normalized blocked tokens."""
    labels: list[str] = []
    blocked: set[str] = set()
    for match in _EXCLUSION_REGEX.finditer(idea):
        raw_term = " ".join(match.group(1).lower().split())
        label = f"no {raw_term}"
        if label not in labels:
            labels.append(label)
        blocked.add(raw_term)
        blocked.update(_EXCLUSION_SYNONYMS.get(raw_term, {raw_term}))
    return labels, blocked


def is_term_excluded(value: str | None, blocked: set[str]) -> bool:
    """Return True when a material, skill, or text value hits an explicit user exclusion."""
    if not value or not blocked:
        return False
    norm = value.strip().casefold()
    if norm in blocked:
        return True
    tokens = set(re.findall(r"[a-z]+", norm))
    return any(b in tokens or (len(b) >= 4 and b in norm) for b in blocked)


def decompose_pathways(
    brief: Brief,
    base_tasks: list[Task],
    blocked: set[str],
) -> tuple[list[PathwayTemplate], list[Task]]:
    """Expand an ambiguous brief into OR/AND fabrication pathways alongside AND tasks."""
    filtered_tasks = [t for t in base_tasks if not is_term_excluded(t.skill, blocked)]
    if _AWARD_INTENT_RE.search(brief.idea):
        candidates = [
            PathwayTemplate("p-acrylic-1skill", "1-Skill Polished Acrylic", "acrylic", ("Acrylic fabrication",)),
            PathwayTemplate("p-metal-1skill", "1-Skill Brushed Metal / Brass", "metal", ("Metal fabrication",)),
            PathwayTemplate("p-wood-1skill", "1-Skill Carved Timber Plaque", "wood", ("Woodworking",)),
            PathwayTemplate("p-metal-acrylic-2skill", "2-Skill Metal Base + Acrylic Plaque", None, ("Metal fabrication", "Acrylic fabrication")),
            PathwayTemplate("p-metal-wood-2skill", "2-Skill Metal + Carved Wood Combo", None, ("Metal fabrication", "Woodworking")),
            PathwayTemplate("p-resin-metal-2skill", "2-Skill Cast Epoxy Resin + Metal Frame", "epoxy resin", ("Resin casting", "Metal fabrication")),
            PathwayTemplate("p-full-3skill", "3-Skill Metal + Wood + Painted Finish", None, ("Metal fabrication", "Woodworking", "Painting")),
        ]
        active_templates: list[PathwayTemplate] = []
        for tmpl in candidates:
            if tmpl.material and is_term_excluded(tmpl.material, blocked):
                continue
            if any(is_term_excluded(skill, blocked) for skill in tmpl.required_skills):
                continue
            if brief.material and tmpl.material:
                bmat = brief.material.casefold()
                tmat = tmpl.material.casefold()
                broad_metal = tmat == "metal" and bmat in {"steel", "brass", "iron", "aluminum", "copper", "metal"}
                broad_wood = tmat == "wood" and bmat in {"wood", "timber", "oak", "mahogany", "teak"}
                if not (bmat in tmat or tmat in bmat or broad_metal or broad_wood):
                    # Keep multi-material combos that include the requested material skill, skip conflicting single-material options.
                    continue
            active_templates.append(tmpl)

        seen_skills = {t.skill.casefold() for t in filtered_tasks}
        expanded_tasks = list(filtered_tasks)
        skill_descriptions = {
            "Metal fabrication": "Form, forge, or weld the metallic award structure",
            "Acrylic fabrication": "Laser-cut, engrave, and polish clear or frosted acrylic",
            "Woodworking": "Carve and finish a hardwood trophy base or plaque",
            "Resin casting": "Pour and polish cast epoxy resin details",
            "Painting": "Hand-letter or finish custom decorative detailing",
        }
        for tmpl in active_templates:
            for skill in tmpl.required_skills:
                if skill.casefold() not in seen_skills:
                    seen_skills.add(skill.casefold())
                    expanded_tasks.append(
                        Task(skill=skill, task=skill_descriptions.get(skill, f"Deliver {skill} component"))
                    )
        return active_templates, expanded_tasks

    if not filtered_tasks:
        return [], []

    primary = PathwayTemplate(
        pathway_id="p-primary",
        label=" + ".join(t.skill for t in filtered_tasks),
        material=brief.material,
        required_skills=tuple(t.skill for t in filtered_tasks),
    )
    return [primary], filtered_tasks


def extract_query_profile(idea: str) -> tuple[str, set[str]]:
    """Derive target domain and normalized/expanded tokens from buyer query."""
    query_domain = "general"
    for dom_name, pattern in _DOMAIN_QUERY_PATTERNS:
        if re.search(pattern, idea, re.I):
            query_domain = dom_name
            break

    raw_tokens = {
        tok
        for tok in re.findall(r"[a-z]{3,}", idea.lower())
        if tok not in _QUERY_STOPWORDS
    }
    expanded: set[str] = set(raw_tokens)
    for tok in raw_tokens:
        expanded.update(_TOKEN_EXPANSIONS.get(tok, (tok,)))
    return query_domain, expanded


def compute_history_alignment(
    query_domain: str,
    query_tokens: set[str],
    maker_tags: list[IndexedTag],
    work_kinds: dict[str, str] | None = None,
) -> tuple[float, float, int]:
    """Compute (history_alignment, evidence_depth, matched_project_count) from indexed tags."""
    if not maker_tags:
        return 0.0, 0.0, 0

    kinds = work_kinds or {}
    best_tag_score = 0.0
    weighted_hits = 0.0
    matched_projects = 0

    for tag in maker_tags:
        kind = kinds.get(tag.item_id, "Project" if tag.item_id != "_profile" else "_profile")
        kind_weight = 1.5 if kind == "Project" else (1.0 if kind == "Product" else 0.5)

        domain_hit = query_domain != "general" and tag.domain == query_domain
        tag_tokens = {
            tok
            for piece in [*tag.keywords, *tag.materials, *tag.evidence_quotes]
            for tok in re.findall(r"[a-z]{3,}", piece.lower())
        }
        overlap = len(query_tokens & tag_tokens)
        overlap_ratio = overlap / max(1, min(4, len(query_tokens))) if query_tokens else 0.0

        raw_tag_align = (0.60 if domain_hit else 0.0) + 0.40 * min(1.0, overlap_ratio * 1.5)
        weighted_align = min(1.0, raw_tag_align * (kind_weight / 1.5 if kind != "Project" else 1.0))
        if weighted_align > best_tag_score:
            best_tag_score = weighted_align

        if domain_hit or overlap > 0:
            weighted_hits += kind_weight
            if kind == "Project":
                matched_projects += 1
        elif tag.evidence_quotes:
            weighted_hits += 0.35 * kind_weight

    history_alignment = round(min(1.0, best_tag_score), 4)
    evidence_depth = round(min(1.0, weighted_hits / 2.5), 4)
    return history_alignment, evidence_depth, matched_projects
