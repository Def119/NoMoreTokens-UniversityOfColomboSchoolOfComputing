"""Single-Prompt Gemini (gemini-flash-lite-latest) evaluator with deterministic replay cache."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

from project.contracts.models import Assessment, Assignment, Brief, Candidate, Maker
from project.discovery.model_adapter import DEFAULT_GEMINI_MODEL
from project.evaluation.scenarios import build_evaluation_suite

REPLAY_PATH = Path(__file__).resolve().parent / "gemini_single_replay.json"


class SinglePromptReplayEntry(BaseModel):
    case_id: str
    model_id: str = DEFAULT_GEMINI_MODEL
    status: Literal["feasible", "infeasible", "needs_confirmation"]
    plan_type: Literal["single", "split", "collaboration"] | None = None
    candidate_ids: list[str] = Field(default_factory=list)
    assignments: list[Assignment] = Field(default_factory=list)
    indicative_total_lkr: int | None = None
    reasons: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    total_tokens: int = 0
    latency_ms: float = 0.0


def call_single_prompt_gemini(
    case_id: str,
    brief: Brief,
    catalogue: list[Maker],
    *,
    offerings: list[Any] | None = None,
) -> SinglePromptReplayEntry:
    """Invoke Gemini in one monolithic prompt (no agent separation or Python math solver)."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("MODEL_ID", "").strip() or DEFAULT_GEMINI_MODEL
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for live single-prompt recording.")

    prompt_payload = {
        "brief": brief.model_dump(mode="json"),
        "catalogue": [m.model_dump(mode="json") for m in catalogue],
        "offerings": [o.model_dump(mode="json") for o in (offerings or [])],
    }
    instruction = (
        "You are a single manufacturing planner agent. Given the buyer's brief and full workshop catalogue JSON, "
        "pick matching candidate workshops and decide feasibility (single, split of up to 2 makers, or multi-craft collaboration). "
        "Return strict JSON with fields: "
        '{"status": "feasible"|"infeasible"|"needs_confirmation", '
        '"plan_type": "single"|"split"|"collaboration"|null, '
        '"candidate_ids": [string], '
        '"assignments": [{"maker_id": string, "quantity": int|null, "task": string|null}], '
        '"indicative_total_lkr": int|null, '
        '"reasons": [string], '
        '"gaps": [string]}.'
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
    import time

    t0 = time.perf_counter()
    payload = None
    for attempt in range(4):
        try:
            with urlopen(req, timeout=30) as res:
                payload = json.load(res)
            break
        except HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"Single-prompt Gemini call failed on {case_id}: {exc}") from exc
        except (URLError, TimeoutError, ValueError) as exc:
            raise RuntimeError(f"Single-prompt Gemini call failed on {case_id}: {exc}") from exc
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    raw_text = payload["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(raw_text)
    usage = payload.get("usageMetadata", {})
    total_tokens = int(usage.get("totalTokenCount", 0))

    raw_assignments = [
        Assignment(
            maker_id=str(a.get("maker_id", "")),
            quantity=a.get("quantity") if (isinstance(a.get("quantity"), int) and a.get("quantity") > 0) else None,
            task=a.get("task"),
        )
        for a in (parsed.get("assignments") or [])
        if a.get("maker_id")
    ]
    total_lkr = parsed.get("indicative_total_lkr")
    if not isinstance(total_lkr, int) or total_lkr < 0:
        total_lkr = None

    return SinglePromptReplayEntry(
        case_id=case_id,
        model_id=model,
        status=parsed.get("status", "needs_confirmation"),
        plan_type=parsed.get("plan_type"),
        candidate_ids=[str(cid) for cid in (parsed.get("candidate_ids") or [])][:3],
        assignments=raw_assignments,
        indicative_total_lkr=total_lkr,
        reasons=[str(r) for r in (parsed.get("reasons") or [])],
        gaps=[str(g) for g in (parsed.get("gaps") or [])],
        total_tokens=total_tokens,
        latency_ms=elapsed_ms,
    )


def load_replay_cache(path: Path = REPLAY_PATH) -> dict[str, SinglePromptReplayEntry]:
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {item["case_id"]: SinglePromptReplayEntry.model_validate(item) for item in raw}


def replay_entry_to_result(
    entry: SinglePromptReplayEntry,
    catalogue: list[Maker],
) -> tuple[list[Candidate], Assessment, int, int]:
    """Convert recorded single-prompt response to (candidates[:3], assessment, revisions=0, tokens)."""
    by_id = {m.maker_id: m for m in catalogue}
    cands = []
    for mid in entry.candidate_ids[:3]:
        maker = by_id.get(mid)
        cands.append(
            Candidate(
                maker_id=mid,
                evidence_ids=[maker.evidence_id] if maker is not None else [mid],
                reason=f"Single-prompt Gemini selected {mid}",
                missing=[],
            )
        )
    assessment = Assessment(
        status=entry.status,
        plan_type=entry.plan_type,
        assignments=entry.assignments,
        indicative_total_lkr=entry.indicative_total_lkr,
        reasons=entry.reasons or ["Single-prompt Gemini output."],
        gaps=entry.gaps,
    )
    return cands, assessment, 0, entry.total_tokens


def record_all_replay(path: Path = REPLAY_PATH) -> list[SinglePromptReplayEntry]:
    suite = build_evaluation_suite()
    existing = load_replay_cache(path)
    by_id: dict[str, SinglePromptReplayEntry] = dict(existing)
    for case in suite:
        if case.case_id in by_id:
            continue
        entry = call_single_prompt_gemini(
            case.case_id,
            case.brief,
            case.catalogue,
            offerings=case.offerings,
        )
        by_id[case.case_id] = entry
        ordered = [by_id[c.case_id].model_dump(mode="json") for c in suite if c.case_id in by_id]
        path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded {case.case_id}: status={entry.status} (expected={case.expected_status}) tokens={entry.total_tokens}")
    entries = [by_id[c.case_id] for c in suite]
    print(f"Wrote {len(entries)} entries to {path}")
    return entries


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    record_all_replay()
