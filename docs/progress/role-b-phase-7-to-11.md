# Role B Progress Log — Phase 7–11 Provider Adapter, Evidence Validation & Split Recheck

**Date:** 2026-11-29  
**Owner:** Developer B (Discovery, Catalogue Seed, Evidence, Provider Adapter)  
**Branch:** `phase-1/foundation`

## Summary of Phase 7–11 Work

### 1. Validated Provider Adapter ([project/discovery/model_adapter.py](../../project/discovery/model_adapter.py))
- Implemented `validate_interpretation(raw, sources)` and `interpret_brief(idea, sources)`:
  - Automatically defaults `MODEL_ID` to `gemini-flash-lite-latest` when `MODEL_PROVIDER=gemini` and `MODEL_ID` is unset.
  - Validates every returned `Tag` against `0 <= tag.source < len(sources)`, verifies non-empty exact/case-insensitive substring quotes inside `sources[tag.source]`, and filters mismatched skills.
- Updated `discover()` in [project/discovery/discover_agent.py](../../project/discovery/discover_agent.py) to invoke `interpret_brief(...)` and validate every `Candidate.evidence_ids` against the workshop's known catalogue IDs.

### 2. Split Quality & Cost Recheck ([project/discovery/discover_agent.py](../../project/discovery/discover_agent.py) & [agent_runner.py](../../project/api/agent_runner.py))
- Added `SplitRecheckResult` and `recheck_split(brief, assignments, catalogue, candidates)` (exported via `project.discovery.__init__.py`):
  - Enforces max 2 split workshops, matching primary craft skill, and material compatibility across partners.
  - Verifies grounded portfolio evidence and surfaces missing-review quality warnings.
  - Recomputes combined indicative cost `sum(quantity * unit_price_lkr)` against `brief.budget_lkr` and flags missing unit prices.
- Wired `recheck_split()` into [project/api/agent_runner.py](../../project/api/agent_runner.py) whenever Feasibility returns `plan_type == "split"`, recording the recheck result in `trace` and downgrading `feasible` if quality or budget checks fail.

### 3. Tests ([project/discovery/test_phase3_adapter_and_recheck.py](../../project/discovery/test_phase3_adapter_and_recheck.py))
- Added 5 unit tests covering out-of-range source index filtering, hallucinated quote filtering, mocked Gemini JSON parsing with `null` question, missing-key `503` handling, and `recheck_split` approval/over-budget/material-mismatch cases.

## Verification Run
- Live Gemini `discover(...)` check (`MODEL_PROVIDER=gemini`, `MODEL_ID=gemini-flash-lite-latest`) on `"I want a painted wooden display for my cafe wall"`: returned grounded workshop evidence IDs across cafe woodwork/painting makers and clarification prompt.
- `.\.venv\Scripts\python.exe -m pytest -v`: **32 passed** (`18` discovery tests + `14` Role A API/acceptance/Neon tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` passed (`1.01s`).
