"""Phase 11-14 portfolio citation audit and missing-fact tests for Role B."""
from unittest.mock import patch

from project.contracts.models import Brief
from project.discovery.catalogue import (
    audit_catalogue,
    load_pilot_catalogue,
    to_contract_makers,
)
from project.discovery.discover_agent import discover


def test_pilot_catalogue_audit_covers_all_categories_and_citations():
    entries = load_pilot_catalogue()
    audit = audit_catalogue(entries)

    assert 12 <= audit.total_makers <= 15
    assert audit.total_makers == 14
    assert audit.unindexed_works == []
    assert audit.indexed_works == audit.total_works
    assert len(audit.categories_covered) == 6
    assert "confirmed reviews" in audit.missing_facts_by_maker["textile-apron"]
    assert "confirmed reviews" in audit.missing_facts_by_maker["wood-display"]
    assert "confirmed reviews" in audit.missing_facts_by_maker["metal-ornament"]
    assert set(audit.missing_facts_by_maker["textile-unconfirmed"]) == {
        "available capacity",
        "indicative unit price",
        "lead time",
        "confirmed reviews",
    }


def test_every_visible_candidate_citation_and_missing_fact_across_category_briefs():
    entries = load_pilot_catalogue()
    by_maker = {e.maker_id: e for e in entries}
    contract_makers = to_contract_makers(entries)

    briefs = [
        Brief(idea="I want a painted wooden display for my cafe wall"),
        Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14, divisible=True),
        Brief(idea="A sculpture with steel frame, carved wood and translucent epoxy"),
        Brief(idea="50 forged brass event ornaments", quantity=50, unit="piece", material="brass", deadline_days=12),
        Brief(idea="25 hand-painted wooden gift boxes", quantity=25, unit="piece", material="wood", deadline_days=10),
        Brief(idea="30 heavyweight canvas aprons", quantity=30, unit="apron", material="canvas", deadline_days=12),
        Brief(idea="Cotton drawstring pouches", material="cotton", unit="bag"),
    ]

    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        for brief in briefs:
            result = discover(brief, contract_makers)
            assert result.candidates, f"Expected candidates for brief: {brief.idea}"
            for cand in result.candidates:
                entry = by_maker[cand.maker_id]
                valid_work_ids = {w.id for w in entry.works}
                assert cand.evidence_ids
                assert all(eid in valid_work_ids for eid in cand.evidence_ids)
                if entry.available_units is None:
                    assert "available capacity" in cand.missing
                if entry.unit_price_lkr is None:
                    assert "indicative unit price" in cand.missing
                if entry.lead_days is None:
                    assert "lead time" in cand.missing
                if entry.rating is None or entry.review_count == 0:
                    assert "confirmed reviews" in cand.missing
