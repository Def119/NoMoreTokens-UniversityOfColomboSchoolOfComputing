# Role A Progress Log — Phase 2–7 Sign-off & Phase 7–14 Orchestration, Neon Lifecycle & UI Polish

**Date:** 2026-11-29  
**Owner:** Developer A (Web, API, Auth, Persistence, Integration)  
**Branch:** `phase-1/foundation`

## Phase 2–7 Sign-off
- Confirmed live browser run against Neon PostgreSQL and Firebase Auth (`Neon outcomes OK: 1 requests, 1 enquiries, 6 makers` observed in Neon after live interaction).
- Marked Role A Phase `2–7` complete (`[x]`) in [PHASE_TASKS.md](../PHASE_TASKS.md).

## Phase 7–11 & 11–14 Prep Implemented

### 1. Evidence Sanitization & Bounded Single-Retry Orchestration
- Updated [project/api/agent_runner.py](../../project/api/agent_runner.py) with `_sanitize_candidates(...)` so any `evidence_ids` returned by Discovery (including when Role B's live module connects) are verified against the workshop's actual catalogue IDs before reaching Feasibility or the UI; unverified IDs or unknown makers are filtered and recorded in `trace`.
- Added `test_bounded_single_retry_and_evidence_sanitization` in [project/api/test_api.py](../../project/api/test_api.py) verifying that an `infeasible` shortfall triggers at most one revision call to `discover` with `feedback` and strips unverified evidence IDs.

### 2. Outcome & Qualified Exposure Summary (`GET /api/v1/outcomes` & `#outcomes`)
- Added `MakerExposureOut` and `OutcomeSummaryOut` in [project/api/schemas.py](../../project/api/schemas.py).
- Added `_compute_outcome_summary` and `get_outcome_summary()` to both `MemoryStore` and `PostgresStore` ([project/api/store.py](../../project/api/store.py)), and exposed `GET /api/v1/outcomes` in [project/api/routes.py](../../project/api/routes.py).
- Added `fetchOutcomes()` in [project/web/src/api.ts](../../project/web/src/api.ts) and `OutcomesView` (`#outcomes`) in [project/web/src/MarketViews.tsx](../../project/web/src/MarketViews.tsx), linked from the footer in [project/web/src/main.tsx](../../project/web/src/main.tsx).

### 3. Three-Scenario UI Polish
- Updated `RequestAssessmentPanel` and `Buyer` in [project/web/src/MarketViews.tsx](../../project/web/src/MarketViews.tsx):
  - Candidate cards now show work titles alongside evidence IDs (e.g., `Café wall shelving (shelf)`).
  - Reopening a saved brief from `#sent` restores all constraint fields (`quantity`, `unit`, `material`, `deadline_days`, `budget_lkr`, `divisible`).
  - Added three sample-scenario quick-fill buttons (*Café wall commission*, *200 bags · 14 days (split)*, *200 bags · 2 days (infeasible)*) to rehearse the three acceptance journeys smoothly.

### 4. Live Neon PostgreSQL Lifecycle & Resilience Tests
- Added [project/api/test_postgres_integration.py](../../project/api/test_postgres_integration.py) testing the full `PostgresStore` lifecycle against live Neon (`accounts` → `makers` profile update → `portfolio_items` publish & search → `requests`/`runs` create, refine & decision → `enquiries` send, maker inbox & reply → `get_outcome_summary()`), with full cleanup of synthetic rows.
- Added `test_outcomes_summary_and_provider_failure_resilience` in [project/api/test_api.py](../../project/api/test_api.py) verifying manual catalogue browsing and direct enquiries remain operational when the AI provider returns `503`.

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **11 passed** (`project/api/test_api.py` 8 tests, `project/api/test_postgres_integration.py` 1 live Neon test, `project/discovery/test_skills.py` 2 tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` succeeded (`dist/assets/index-Ck-9nHPI.js`, 926ms).
