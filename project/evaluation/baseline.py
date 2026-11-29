"""Rule-based and NER + TF-IDF Cosine Similarity baselines for empirical evaluation."""
from __future__ import annotations

from collections import Counter
import math
import re

from project.contracts.models import Assessment, Assignment, Brief, Candidate, Maker

_NER_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "custom", "for",
    "from", "get", "have", "i", "in", "into", "is", "it", "made", "make", "my",
    "need", "no", "not", "of", "on", "or", "part", "parts", "piece", "pieces",
    "want", "with", "without", "within", "would", "unique", "something",
})


def _tokenize_entities(text: str) -> list[str]:
    """Extract lowercase content noun/verb tokens without negation or syntax understanding."""
    return [
        tok
        for tok in re.findall(r"[a-z]{3,}", text.lower())
        if tok not in _NER_STOPWORDS
    ]


def run_rule_baseline(brief: Brief, catalogue: list[Maker]) -> tuple[list[Candidate], Assessment, int]:
    """Cheapest single-supplier rule baseline (no splits, no collaboration, no revisions)."""
    qty = brief.quantity or 1
    eligible = [
        m for m in catalogue
        if (not brief.material or not m.material or brief.material.casefold() in m.material.casefold())
        and (not brief.unit or brief.unit.casefold() == m.unit.casefold())
        and (brief.deadline_days is None or (m.lead_days is not None and m.lead_days <= brief.deadline_days))
        and m.unit_price_lkr is not None
        and m.available_units is not None
        and m.available_units >= qty
    ]
    eligible.sort(key=lambda m: (m.unit_price_lkr or 0, m.maker_id))
    cands = [
        Candidate(maker_id=m.maker_id, evidence_ids=[m.evidence_id], reason=m.sample, missing=[])
        for m in eligible[:3]
    ]
    if not eligible:
        return cands, Assessment(
            status="infeasible",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Rule baseline found no single supplier meeting all constraints."],
            gaps=[],
        ), 0

    best = eligible[0]
    total = qty * (best.unit_price_lkr or 0)
    if brief.budget_lkr is not None and total > brief.budget_lkr:
        return cands, Assessment(
            status="infeasible",
            plan_type="single",
            assignments=[Assignment(maker_id=best.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=["Rule baseline exceeded budget."],
            gaps=[],
        ), 0

    return cands, Assessment(
        status="feasible",
        plan_type="single",
        assignments=[Assignment(maker_id=best.maker_id, quantity=qty)],
        indicative_total_lkr=total,
        reasons=["Cheapest single eligible supplier."],
        gaps=[],
    ), 0


def run_ner_tfidf_cosine(brief: Brief, catalogue: list[Maker]) -> tuple[list[Candidate], Assessment, int]:
    """TF-IDF + cosine keyword matching baseline over flat maker text (no decomposition, exclusions, splits, or rate math)."""
    query_tokens = _tokenize_entities(
        f"{brief.idea} {brief.material or ''} {brief.unit or ''}"
    )
    if not query_tokens or not catalogue:
        return [], Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["NER+TF-IDF found no overlapping tokens."],
            gaps=["Clarify keywords."],
        ), 0

    docs = [
        _tokenize_entities(f"{m.skill} {m.material or ''} {m.sample} {m.unit}")
        for m in catalogue
    ]
    n_docs = len(docs)
    df: Counter[str] = Counter()
    for doc in docs:
        df.update(set(doc))

    def _tfidf_vec(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        return {
            tok: (cnt / max(1, len(tokens))) * (math.log((n_docs + 1) / (df.get(tok, 0) + 1)) + 1.0)
            for tok, cnt in tf.items()
        }

    q_vec = _tfidf_vec(query_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values()))

    scored: list[tuple[float, Maker]] = []
    for maker, doc_tokens in zip(catalogue, docs):
        d_vec = _tfidf_vec(doc_tokens)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        cos = dot / (q_norm * d_norm) if q_norm > 0 and d_norm > 0 else 0.0
        if cos > 0:
            scored.append((cos, maker))

    scored.sort(key=lambda item: (-item[0], item[1].unit_price_lkr or 10**9, item[1].maker_id))
    top_makers = [m for _, m in scored[:3]]
    cands = [
        Candidate(
            maker_id=m.maker_id,
            evidence_ids=[m.evidence_id],
            reason=f"TF-IDF cosine={sim:.2f}: {m.sample}",
            missing=[],
        )
        for sim, m in scored[:3]
    ]
    if not top_makers:
        return [], Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["NER+TF-IDF cosine similarity had 0 lexical matches."],
            gaps=["Try keywords matching workshop descriptions."],
        ), 0

    best = top_makers[0]
    qty = brief.quantity or 1
    if best.available_units is None or best.unit_price_lkr is None or best.lead_days is None:
        return cands, Assessment(
            status="needs_confirmation",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Top TF-IDF match lacks capacity, pricing, or lead time."],
            gaps=["Confirm workshop availability."],
        ), 0
    if best.available_units < qty or (brief.deadline_days is not None and best.lead_days > brief.deadline_days):
        return cands, Assessment(
            status="infeasible",
            plan_type=None,
            assignments=[],
            indicative_total_lkr=None,
            reasons=["Top TF-IDF match fails single-workshop quantity or deadline check."],
            gaps=[],
        ), 0
    total = qty * best.unit_price_lkr
    if brief.budget_lkr is not None and total > brief.budget_lkr:
        return cands, Assessment(
            status="infeasible",
            plan_type="single",
            assignments=[Assignment(maker_id=best.maker_id, quantity=qty)],
            indicative_total_lkr=total,
            reasons=["Top TF-IDF match exceeds budget."],
            gaps=[],
        ), 0

    return cands, Assessment(
        status="feasible",
        plan_type="single",
        assignments=[Assignment(maker_id=best.maker_id, quantity=qty)],
        indicative_total_lkr=total,
        reasons=[f"Top TF-IDF cosine match ({best.maker_id}) selected."],
        gaps=[],
    ), 0
