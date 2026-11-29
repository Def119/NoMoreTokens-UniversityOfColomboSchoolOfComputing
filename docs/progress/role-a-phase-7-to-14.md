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

### 3. Three-Scenario UI Polish & Unified Planner Access
- Updated `RequestAssessmentPanel` and `Buyer` in [project/web/src/MarketViews.tsx](../../project/web/src/MarketViews.tsx):
  - Candidate cards now show work titles alongside evidence IDs (e.g., `Café wall shelving (shelf)`).
  - Reopening a saved brief from `#sent` restores all constraint fields (`quantity`, `unit`, `material`, `deadline_days`, `budget_lkr`, `divisible`).
  - Added three sample-scenario quick-fill buttons (*Café wall commission*, *200 bags · 14 days (split)*, *200 bags · 2 days (infeasible)*) to rehearse the three acceptance journeys smoothly.
  - Added stateless `POST /api/v1/discovery/plan` ([routes.py](../../project/api/routes.py), [schemas.py](../../project/api/schemas.py)) and removed the `SkillResults` fallback in `Buyer`: any visitor or signed-in maker (`wood@makewise.test`) now receives the full Discovery + Feasibility assessment and refinement loop (`feasible · split`, `infeasible`, `needs_confirmation`, `gaps`, `trace`) without creating persisted buyer requests or allowing makers to approve buyer requests.
- Updated [project/web/src/firebase.ts](../../project/web/src/firebase.ts) to use `onIdTokenChanged` for automatic ID token refresh.

### 4. Live Neon PostgreSQL Lifecycle & Resilience Tests
- Added [project/api/test_postgres_integration.py](../../project/api/test_postgres_integration.py) testing the full `PostgresStore` lifecycle against live Neon (`accounts` → `makers` profile update → `portfolio_items` publish & search → `requests`/`runs` create, refine & decision → `enquiries` send, maker inbox & reply → `get_outcome_summary()`), with full cleanup of synthetic rows.
- Added `test_outcomes_summary_and_provider_failure_resilience`, `test_optional_material_unit_and_collaboration_budget`, `test_split_picks_valid_same_skill_pair_and_respects_divisible_flag`, and `test_public_discovery_plan_works_for_any_user_without_mutating_buyer_requests` in [project/api/test_api.py](../../project/api/test_api.py).

### 5. Phase 11–14 Acceptance Journeys, Collaboration Fix & Navigation Polish
- Fixed collaboration workshop selection in [project/api/agent_runner.py](../../project/api/agent_runner.py) (`_fallback_assess`) to pick at most one best-matching workshop per task/skill (preferring primary `capabilities.skill` match and lower `unit_price_lkr`), preventing incidental secondary matches (such as `cast` matching `"carved channel"`) from inflating a café wall collaboration (`wood` + `paint` = `LKR 29,000` rather than `LKR 51,000`).
- Added `Outcomes & exposure` (`#outcomes`) to the primary header navigation in [project/web/src/main.tsx](../../project/web/src/main.tsx) and direct `Open profile & send enquiry →` / `View outcome counts →` links inside `RequestAssessmentPanel` ([project/web/src/MarketViews.tsx](../../project/web/src/MarketViews.tsx)).
- Added [project/api/test_acceptance_journeys.py](../../project/api/test_acceptance_journeys.py) verifying all three acceptance journeys end-to-end (`test_journey_1_cafe_commission_two_accounts_and_outcomes` and `test_journey_2_and_3_divisible_split_and_unavailable_cases`).

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **16 passed** (`test_acceptance_journeys.py` 2 tests, `test_api.py` 11 tests, `test_postgres_integration.py` 1 live Neon test, `test_skills.py` 2 tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` succeeded (`dist/assets/index-C4bm5VCA.js`, 1.09s).
