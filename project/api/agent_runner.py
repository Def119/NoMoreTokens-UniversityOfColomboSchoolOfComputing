"""API orchestrator delegating request runs to the compiled LangGraph StateGraph."""
from datetime import date
import importlib
from typing import cast

from project.api.graph_runner import run_makewise_graph, sanitize_candidates, to_contract_catalogue
from project.api.schemas import MakerPublicOut, RequestRunResult
from project.contracts.models import Assess, BookingSpec, Brief, Discover


def _load_discover() -> Discover | None:
    try:
        mod = importlib.import_module("project.discovery")
        fn = getattr(mod, "discover", None)
        return cast(Discover, fn) if callable(fn) else None
    except ImportError:
        return None


def _load_assess() -> Assess | None:
    try:
        mod = importlib.import_module("project.feasibility")
        fn = getattr(mod, "assess", None)
        return cast(Assess, fn) if callable(fn) else None
    except ImportError:
        return None


def _load_split_recheck():
    try:
        mod = importlib.import_module("project.discovery")
        fn = getattr(mod, "recheck_split", None)
        return fn if callable(fn) else None
    except ImportError:
        return None


def run_request_pipeline(
    brief: Brief,
    catalogue_public: list[MakerPublicOut],
    mode: str = "fixture",
    exposure_counts: dict[str, int] | None = None,
    bookings: list[BookingSpec] | None = None,
    reference_date: date | None = None,
) -> tuple[RequestRunResult, list[str]]:
    """Run the 3-agent LangGraph orchestrator (Discover <-> Assess <-> Recheck)."""
    return run_makewise_graph(
        brief,
        catalogue_public,
        mode=mode,
        exposure_counts=exposure_counts,
        bookings=bookings,
        reference_date=reference_date,
        discover_fn=_load_discover(),
        assess_fn=_load_assess(),
        recheck_fn=_load_split_recheck(),
    )


__all__ = [
    "run_request_pipeline",
    "sanitize_candidates",
    "to_contract_catalogue",
]
