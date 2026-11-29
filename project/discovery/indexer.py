"""Agent 1: Write-Time Catalogue & Portfolio Indexer.

Extracts structured skill, material, domain, and keyword tags when a maker
updates their profile, offerings, or portfolio showcase works. Validates every
evidence_quote as a literal substring of the source text and uses source_hash
invalidation so unchanged items never trigger redundant extraction.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

from project.contracts.models import IndexedTag
from project.discovery.model_adapter import DEFAULT_GEMINI_MODEL
from project.discovery.skills import RULES, verify_skill_entailment

_SKILL_INDEX_PATTERNS: list[tuple[str, str]] = [
    *[(skill, evidence_pat) for skill, _, _, evidence_pat in RULES],
    ("Acrylic fabrication", r"acrylic|perspex|plexi|laser[- ]?cut"),
]

_MATERIAL_PATTERNS: list[tuple[str, str]] = [
    ("epoxy resin", r"epoxy\s+resin|pigmented\s+epoxy|resin"),
    ("steel", r"\bsteel\b"),
    ("brass", r"\bbrass\b"),
    ("wood", r"\b(?:wood|wooden|timber|oak|mahogany|teak)\b"),
    ("acrylic", r"\bacrylic\b"),
    ("cotton", r"\bcotton\b"),
    ("canvas", r"\bcanvas\b"),
    ("ceramic", r"\b(?:ceramic|clay)\b"),
    ("metal", r"\bmetal(?:work)?\b"),
]

_DOMAIN_PATTERNS: list[tuple[str, str]] = [
    ("awards", r"\b(?:award|trophy|trophies|medallion|plaque|commemorative)\b"),
    ("textile", r"\b(?:tote|bag|bags|apron|pouch|cotton|canvas|sewing|stitch)\b"),
    ("cafe_decor", r"\b(?:caf[eé]|menu|mural|shelv|counter|riser|tile|tiles|display)\b"),
    ("resin_sculpture", r"\b(?:resin|epoxy|inlay|sculpt)\b"),
    ("gifting", r"\b(?:gift|keepsake|ornament)\b"),
    ("metalwork", r"\b(?:steel|welded|metalwork|arch|forged|brass)\b"),
    ("woodwork", r"\b(?:woodwork|oak|mahogany|timber|carved)\b"),
]

_STOPWORDS = frozenset({
    "and", "the", "for", "with", "from", "into", "that", "this", "made",
    "ready", "small", "project", "product", "work", "custom", "bespoke",
})


class RawClaim(BaseModel):
    skill: str
    evidence_quote: str = ""


class RawIndexingOutput(BaseModel):
    domain: str = "general"
    skills: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    evidence_quotes: list[str] = Field(default_factory=list)
    claims: list[RawClaim] = Field(default_factory=list)


def compute_source_hash(source_text: str) -> str:
    """Return a stable SHA-256 digest of whitespace-normalized source text."""
    normalized = " ".join(source_text.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def build_source_text(maker_text: str, work: Any | None = None) -> tuple[str, str, str, str]:
    """Assemble (maker_id, item_id, source_text, work_only_text) cleanly."""
    maker_id = ""
    item_id = "_profile"
    parts: list[str] = []
    work_piece = ""
    if maker_text and maker_text.strip():
        parts.append(maker_text.strip())

    if work is not None:
        if isinstance(work, dict):
            maker_id = str(work.get("maker_id", "") or "")
            item_id = str(work.get("id") or work.get("item_id") or "_profile")
            kind = str(work.get("kind") or "Project").strip()
            title = str(work.get("title") or "").strip()
            desc = str(work.get("description") or "").strip()
        else:
            maker_id = str(getattr(work, "maker_id", "") or "")
            item_id = str(getattr(work, "id", None) or getattr(work, "item_id", None) or "_profile")
            kind = str(getattr(work, "kind", "Project") or "Project").strip()
            title = str(getattr(work, "title", "") or "").strip()
            desc = str(getattr(work, "description", "") or "").strip()
        work_piece = f"{kind}: {title}. {desc}".strip(" :.")
        if work_piece:
            parts.append(work_piece)

    return maker_id, item_id, " | ".join(parts), work_piece


def verify_literal_quotes(quotes: list[str], source_text: str) -> list[str]:
    """Keep only non-empty quotes that appear verbatim as literal substrings."""
    verified: list[str] = []
    seen: set[str] = set()
    for raw_q in quotes:
        quote = raw_q.strip()
        if not quote or quote in seen:
            continue
        if quote in source_text:
            verified.append(quote)
            seen.add(quote)
    return verified


def _dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = item.strip()
        key = clean.casefold()
        if clean and key not in seen:
            seen.add(key)
            out.append(clean)
    return out


def _extract_fixture(
    maker_id: str,
    item_id: str,
    source_text: str,
    work_only_text: str,
    source_hash: str,
) -> IndexedTag:
    # Work's own text drives specific portfolio evidence; full text informs profile fallback & materials.
    scan_text = work_only_text or source_text

    skills: list[str] = []
    quotes: list[str] = []
    for skill_name, pattern in _SKILL_INDEX_PATTERNS:
        m = re.search(pattern, scan_text, re.I)
        if m is not None:
            skills.append(skill_name)
            quotes.append(m.group(0))

    # Fall back to workshop profile context only when the work text has no explicit skill match.
    if not skills and scan_text != source_text:
        for skill_name, pattern in _SKILL_INDEX_PATTERNS:
            m = re.search(pattern, source_text, re.I)
            if m is not None:
                skills.append(skill_name)
                quotes.append(m.group(0))

    materials: list[str] = []
    for mat_name, pattern in _MATERIAL_PATTERNS:
        m = re.search(pattern, source_text, re.I)
        if m is not None:
            materials.append(mat_name)
            quotes.append(m.group(0))

    domain = "general"
    for dom_name, pattern in _DOMAIN_PATTERNS:
        if re.search(pattern, source_text, re.I):
            domain = dom_name
            break

    tokens = re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", scan_text.lower())
    keywords = _dedupe_preserve([tok for tok in tokens if tok not in _STOPWORDS])[:15]

    verified_quotes = verify_literal_quotes(quotes, source_text)
    return IndexedTag(
        maker_id=maker_id,
        item_id=item_id,
        domain=domain,
        skills=_dedupe_preserve(skills),
        materials=_dedupe_preserve(materials),
        keywords=keywords,
        evidence_quotes=verified_quotes,
        source_hash=source_hash,
    )


def _call_gemini_indexer(prompt_payload: dict[str, Any]) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("MODEL_ID", "").strip() or DEFAULT_GEMINI_MODEL
    if not api_key:
        raise HTTPException(503, "GEMINI_API_KEY is not configured for indexer.")
    if not re.fullmatch(r"[\w.-]+", model):
        raise HTTPException(503, "Invalid MODEL_ID format for indexer.")

    instruction = (
        "You are a catalogue indexing agent. Extract structured index tags from the workshop text and portfolio work. "
        "Only claim a skill if explicitly evidenced by a process or completed project (material alone does not prove fabrication skill). "
        "Copy EVERY supporting evidence_quote as an EXACT literal verbatim substring from source_text. "
        "Do NOT paraphrase or alter casing/punctuation inside evidence_quote. "
        "Return strict JSON matching: "
        '{"domain": string, "skills": [string], "materials": [string], "keywords": [string], '
        '"evidence_quotes": [string], "claims": [{"skill": string, "evidence_quote": string}]}.'
    )
    body = {
        "systemInstruction": {"parts": [{"text": instruction}]},
        "contents": [{"parts": [{"text": json.dumps(prompt_payload)}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    req = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        with urlopen(req, timeout=25) as res:
            return json.load(res)["candidates"][0]["content"]["parts"][0]["text"]
    except (URLError, HTTPError, TimeoutError, KeyError, IndexError, ValueError) as exc:
        raise HTTPException(503, "Catalogue indexing model call failed.") from exc


def _validate_model_output(
    raw_json: str,
    maker_id: str,
    item_id: str,
    source_text: str,
    source_hash: str,
) -> IndexedTag:
    try:
        parsed = RawIndexingOutput.model_validate_json(raw_json)
    except ValidationError as exc:
        raise ValueError("Invalid JSON schema from indexing model.") from exc

    all_raw_quotes = list(parsed.evidence_quotes) + [
        c.evidence_quote for c in parsed.claims if c.evidence_quote
    ]
    verified_quotes = verify_literal_quotes(all_raw_quotes, source_text)

    if parsed.claims:
        verified_claims = [
            c
            for c in parsed.claims
            if c.skill.strip()
            and verify_literal_quotes([c.evidence_quote], source_text)
            and verify_skill_entailment(c.skill.strip(), c.evidence_quote, context_text=source_text)
        ]
        skills = _dedupe_preserve([c.skill.strip() for c in verified_claims])
        verified_quotes = verify_literal_quotes(
            list(parsed.evidence_quotes) + [c.evidence_quote for c in verified_claims],
            source_text,
        )
    elif all_raw_quotes and not verified_quotes:
        # Model supplied only hallucinated quotes -> reject ungrounded tags.
        skills = []
    elif not verified_quotes:
        skills = []
    else:
        skills = _dedupe_preserve(
            [
                raw_skill
                for raw_skill in parsed.skills
                if raw_skill.strip()
                and any(
                    verify_skill_entailment(raw_skill.strip(), q, context_text=source_text)
                    for q in verified_quotes
                )
            ]
        )

    materials = _dedupe_preserve(parsed.materials) if verified_quotes else []
    keywords = (
        _dedupe_preserve([k for k in parsed.keywords if k.strip()])[:15]
        if verified_quotes
        else []
    )
    return IndexedTag(
        maker_id=maker_id,
        item_id=item_id,
        domain=(parsed.domain or "general").strip().lower() or "general",
        skills=skills,
        materials=materials,
        keywords=keywords,
        evidence_quotes=verified_quotes,
        source_hash=source_hash,
    )


def extract_and_verify_tags(
    maker_text: str,
    work: Any | None = None,
    *,
    maker_id: str | None = None,
    mode: str | None = None,
    generator: Callable[[str], str] | None = None,
) -> IndexedTag:
    """Extract domain, skills, materials, and keywords with literal-quote verification."""
    parsed_maker_id, item_id, source_text, work_only_text = build_source_text(maker_text, work)
    resolved_maker_id = maker_id if maker_id is not None else parsed_maker_id
    source_hash = compute_source_hash(source_text)

    active_mode = (mode or os.getenv("MODEL_PROVIDER", "fixture")).strip() or "fixture"
    if active_mode == "fixture" and generator is None:
        return _extract_fixture(resolved_maker_id, item_id, source_text, work_only_text, source_hash)

    payload = {"source_text": source_text, "maker_id": resolved_maker_id, "item_id": item_id}
    raw_json = generator(source_text) if generator is not None else _call_gemini_indexer(payload)
    return _validate_model_output(raw_json, resolved_maker_id, item_id, source_text, source_hash)


def reindex_work_if_stale(
    maker_text: str,
    work: Any | None = None,
    *,
    maker_id: str | None = None,
    existing_tag: IndexedTag | None = None,
    mode: str | None = None,
    generator: Callable[[str], str] | None = None,
) -> tuple[IndexedTag, bool]:
    """Re-index only when existing_tag is absent or its source_hash no longer matches."""
    parsed_maker_id, item_id, source_text, _ = build_source_text(maker_text, work)
    resolved_maker_id = maker_id if maker_id is not None else parsed_maker_id
    current_hash = compute_source_hash(source_text)
    if (
        existing_tag is not None
        and existing_tag.maker_id == resolved_maker_id
        and existing_tag.item_id == item_id
        and existing_tag.source_hash == current_hash
    ):
        return existing_tag, False

    fresh = extract_and_verify_tags(
        maker_text,
        work,
        maker_id=resolved_maker_id,
        mode=mode,
        generator=generator,
    )
    return fresh, True
