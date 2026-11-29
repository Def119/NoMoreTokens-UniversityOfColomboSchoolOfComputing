"""Phase 11-14 tests exercising compatible and rejected plans on the merged build."""
from unittest.mock import patch

from project.api.agent_runner import run_request_pipeline
from project.api.schemas import MakerCapabilities, MakerPublicOut, ShowcaseWorkOut
from project.contracts.models import Brief
from project.discovery.catalogue import CatalogueEntry
from project.evaluation.frozen_snapshot import (
    SNAPSHOT_PATH,
    _compute_digest,
    build_frozen_snapshot,
    load_frozen_snapshot,
)
from project.evaluation.runner import run_comparison


def _to_public_catalogue(entries: list[CatalogueEntry]) -> list[MakerPublicOut]:
    return [
        MakerPublicOut(
            id=e.maker_id,
            display_name=e.display_name,
            craft=e.craft,
            locality=e.locality,
            services=e.bio,
            bio=e.bio,
            capabilities=MakerCapabilities(
                skill=e.skill,
                material=e.material,
                unit=e.unit,
                available_units=e.available_units,
                lead_days=e.lead_days,
                unit_price_lkr=e.unit_price_lkr,
            ),
            works=[
                ShowcaseWorkOut(
                    id=w.id,
                    maker_id=e.maker_id,
                    kind=w.kind,
                    title=w.title,
                    description=w.description,
                )
                for w in e.works
            ],
        )
        for e in entries
    ]


def test_frozen_snapshot_exists_and_matches_current_catalogue_and_cases():
    assert SNAPSHOT_PATH.is_file()
    loaded = load_frozen_snapshot()
    fresh = build_frozen_snapshot()
    assert len(loaded.catalogue) == 14
    assert len(loaded.cases) == 30
    assert loaded.content_sha256 == _compute_digest(loaded.catalogue, loaded.cases)
    assert loaded.content_sha256 == fresh.content_sha256


def test_merged_build_compatible_and_rejected_plans_end_to_end():
    snapshot = load_frozen_snapshot()
    public_catalogue = _to_public_catalogue(snapshot.catalogue)

    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        # --- Compatible plans ---
        single_res, _ = run_request_pipeline(
            Brief(idea="100 plain cotton bags", quantity=100, unit="bag", material="cotton", deadline_days=14, budget_lkr=100000),
            public_catalogue,
        )
        assert single_res.assessment is not None
        assert single_res.assessment.status == "feasible"
        assert single_res.assessment.plan_type == "single"
        assert single_res.assessment.indicative_total_lkr == 65000

        # 200 bags in 14d (with maker-x 120@650, textile-linen 80@680 -> 132,400 cheapest valid pair!)
        split_res, split_trace = run_request_pipeline(
            Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14, budget_lkr=140000, divisible=True),
            public_catalogue,
        )
        assert split_res.assessment is not None
        assert split_res.assessment.status == "feasible"
        assert split_res.assessment.plan_type == "split"
        assert split_res.assessment.indicative_total_lkr == 132400
        assert any("rechecked split quality and cost" in line.lower() for line in split_trace)

        collab_too_tight, _ = run_request_pipeline(
            Brief(idea="A sculpture with steel, wooden parts and translucent epoxy", deadline_days=14, budget_lkr=60000),
            public_catalogue,
        )
        assert collab_too_tight.assessment is not None
        assert collab_too_tight.assessment.status == "infeasible"
        assert any(e.code == "DEADLINE_EXCEEDED" for e in collab_too_tight.assessment.exclusions)

        collab_res, _ = run_request_pipeline(
            Brief(idea="A sculpture with steel, wooden parts and translucent epoxy", deadline_days=35, budget_lkr=60000),
            public_catalogue,
        )
        assert collab_res.assessment is not None
        assert collab_res.assessment.status == "feasible"
        assert collab_res.assessment.plan_type == "collaboration"
        assert collab_res.assessment.indicative_total_lkr == 25500

        # --- Rejected / needs-confirmation plans ---
        over_budget, _ = run_request_pipeline(
            Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14, budget_lkr=120000, divisible=True),
            public_catalogue,
        )
        assert over_budget.assessment is not None
        assert over_budget.assessment.status == "infeasible"

        # Across all 14 makers, textile-unconfirmed has unknown lead time -> needs_confirmation
        unconfirmed_deadline, _ = run_request_pipeline(
            Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=2, divisible=True),
            public_catalogue,
        )
        assert unconfirmed_deadline.assessment is not None
        assert unconfirmed_deadline.assessment.status == "needs_confirmation"

        # Across known-lead-time makers, 2-day deadline is strictly infeasible
        bad_deadline, _ = run_request_pipeline(
            Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=2, divisible=True),
            [m for m in public_catalogue if m.id != "textile-unconfirmed"],
        )
        assert bad_deadline.assessment is not None
        assert bad_deadline.assessment.status == "infeasible"

        bad_material, _ = run_request_pipeline(
            Brief(idea="50 leather tote bags", quantity=50, unit="bag", material="leather", deadline_days=14, divisible=True),
            public_catalogue,
        )
        assert bad_material.assessment is not None
        assert bad_material.assessment.status == "infeasible"

        missing_cap, _ = run_request_pipeline(
            Brief(idea="40 cotton drawstring pouches", quantity=40, unit="bag", material="cotton", deadline_days=14),
            [m for m in public_catalogue if m.id == "textile-unconfirmed"],
        )
        assert missing_cap.assessment is not None
        assert missing_cap.assessment.status == "needs_confirmation"
        assert missing_cap.assessment.indicative_total_lkr is None

        vague, _ = run_request_pipeline(
            Brief(idea="Something unique for a store opening"),
            public_catalogue,
        )
        assert vague.assessment is None
        assert vague.questions


def test_merged_comparison_runner_on_frozen_30_cases():
    snapshot = load_frozen_snapshot()
    with patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"}):
        report = run_comparison(snapshot.cases, model_mode="fixture")
    two_agent = next(m for m in report.metrics if m.approach == "two_agent")
    assert two_agent.total_cases == 30
    assert two_agent.correct_status_count == 30
    assert two_agent.feasible_fulfilment_rate == 1.0
