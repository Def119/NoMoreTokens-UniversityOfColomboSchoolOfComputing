"""Frozen catalogue and evaluation inputs snapshot for reproducible Phase 14-18 runs."""
import hashlib
import json
from pathlib import Path
from pydantic import BaseModel

from project.discovery.catalogue import CatalogueEntry, load_pilot_catalogue
from project.evaluation.scenarios import build_evaluation_suite
from project.feasibility.spec import FeasibilityCase

SNAPSHOT_PATH = Path(__file__).resolve().parent / "frozen_inputs.json"


class FrozenSnapshot(BaseModel):
    version: str = "phase4-freeze-v1"
    catalogue: list[CatalogueEntry]
    cases: list[FeasibilityCase]
    content_sha256: str


_STEP1_OPTIONAL_FIELDS = {
    "score_breakdown": None,
    "history_alignment_score": None,
    "matched_project_count": 0,
    "matched_evidence_titles": [],
    "pathway_id": None,
    "pathways": [],
    "decomposed_skills": [],
    "uncovered_tasks": [],
    "exclusions": [],
    "is_estimated": False,
    "estimated_days_range": None,
    "selectable_options": [],
    "selected_pathway_id": None,
    "offerings": [],
    "indexed_tags": [],
    "work_kinds": {},
    "parallel_stages": False,
    "strict_material": True,
    "substitutions": [],
    "requires_buyer_approval": False,
    "booked_days": 0,
    "booked_units": 0,
    "capacity_confirmed": True,
}


def _strip_step1_defaults(obj):
    if isinstance(obj, list):
        return [_strip_step1_defaults(x) for x in obj]
    if isinstance(obj, dict):
        return {
            k: _strip_step1_defaults(v)
            for k, v in obj.items()
            if not (k in _STEP1_OPTIONAL_FIELDS and v == _STEP1_OPTIONAL_FIELDS[k])
        }
    return obj


def _compute_digest(catalogue: list[CatalogueEntry], cases: list[FeasibilityCase]) -> str:
    payload = json.dumps(
        {
            "catalogue": _strip_step1_defaults([c.model_dump(mode="json") for c in catalogue]),
            "cases": _strip_step1_defaults([c.model_dump(mode="json") for c in cases]),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_frozen_snapshot() -> FrozenSnapshot:
    catalogue = load_pilot_catalogue()
    cases = build_evaluation_suite()
    digest = _compute_digest(catalogue, cases)
    return FrozenSnapshot(catalogue=catalogue, cases=cases, content_sha256=digest)


def export_frozen_snapshot(path: Path = SNAPSHOT_PATH) -> FrozenSnapshot:
    snapshot = build_frozen_snapshot()
    path.write_text(snapshot.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return snapshot


def load_frozen_snapshot(path: Path = SNAPSHOT_PATH) -> FrozenSnapshot:
    return FrozenSnapshot.model_validate_json(path.read_bytes())


if __name__ == "__main__":
    snap = export_frozen_snapshot()
    print(
        f"Exported {SNAPSHOT_PATH.name}: makers={len(snap.catalogue)}, "
        f"cases={len(snap.cases)}, sha256={snap.content_sha256[:12]}"
    )
