# Role A Progress Log — Phase 2–7 Sign-off & Phase 7–14 Outcomes/Resilience

**Date:** 2026-11-29  
**Owner:** Developer A (Web, API, Auth, Persistence, Integration)  
**Branch:** `phase-1/foundation`

## Phase 2–7 Sign-off
- Confirmed live browser run against Neon PostgreSQL and Firebase Auth (`Neon outcomes OK: 1 requests, 1 enquiries, 6 makers` observed in Neon after live interaction).
- Marked Role A Phase `2–7` complete (`[x]`) in [PHASE_TASKS.md](../PHASE_TASKS.md).

## New Features Implemented (Phase 7–14 Prep)

### 1. Outcome & Qualified Exposure Summary API
- Added `MakerExposureOut` and `OutcomeSummaryOut` in [project/api/schemas.py](../../project/api/schemas.py).
- Added shared aggregator `_compute_outcome_summary` and `get_outcome_summary()` in both `MemoryStore` and `PostgresStore` ([project/api/store.py](../../project/api/store.py)), counting:
  - Total briefs evaluated and status breakdown (`feasible`, `needs_confirmation`, `infeasible`, `clarifying`)
  - Simulated buyer decisions (`quote_requested`, `approved`)
  - Workshop enquiries sent and replied
  - Per-workshop candidate appearances, assigned plans, and enquiries received
- Exposed `GET /api/v1/outcomes` in [project/api/routes.py](../../project/api/routes.py).

### 2. Outcomes & Exposure Web View
- Added `fetchOutcomes()` in [project/web/src/api.ts](../../project/web/src/api.ts).
- Added `OutcomesView` in [project/web/src/MarketViews.tsx](../../project/web/src/MarketViews.tsx) and mounted `#outcomes` in [project/web/src/main.tsx](../../project/web/src/main.tsx) with a footer link (`Outcomes & exposure`).

### 3. Resilience & Summary Tests
- Added `test_outcomes_summary_and_provider_failure_resilience` in [project/api/test_api.py](../../project/api/test_api.py) verifying:
  - Accurate outcome counts and per-workshop exposure metrics after a split request + simulated approval + enquiry.
  - Model provider failure (`503` from `interpret`) leaves manual catalogue browsing (`GET /api/v1/makers`) and direct enquiries (`POST /api/v1/enquiries`) operational.

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **9 passed** (`project/api/test_api.py` 7 tests + `project/discovery/test_skills.py` 2 tests).
- `PostgresStore.get_outcome_summary()` against live Neon: `Neon outcomes OK: 1 requests, 1 enquiries, 6 makers`.
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` succeeded (`dist/assets/index-C7n6IzmA.js`, 995ms).
