# Progress Log — Step 11: Booked Capacity & Open-Slot Availability Accounting

## Summary of Changes
- **Database Migration (`project/db/005_offering_availability.sql`)**:
  - Added `booked_days` (`INT NOT NULL DEFAULT 0`), `booked_units` (`INT NOT NULL DEFAULT 0`), and `capacity_confirmed` (`BOOLEAN NOT NULL DEFAULT true`) to `maker_offerings`; applied migration to Neon (`Smoke OK: makers=14, portfolio_items=17, maker_offerings=14, portfolio_skill_tags=17, accounts=2`).
- **Contracts, API Schemas & Store (`project/contracts/models.py`, `project/api/schemas.py`, `project/api/store.py`, `project/evaluation/frozen_snapshot.py`)**:
  - Added `booked_days`, `booked_units`, and `capacity_confirmed` to `OfferingSpec`, `OfferingCreate`, `OfferingUpdate`, `MemoryStore`, and all `PostgresStore` `maker_offerings` SELECT/INSERT/UPDATE queries (plus `_STEP1_OPTIONAL_FIELDS` in `frozen_snapshot.py`).
- **Feasibility Solver (`project/feasibility/assess_agent.py`)**:
  - Updated `_resolve_capability()` so rate capacity computes `open_days = max(0, deadline_days - booked_days)` and `effective_capacity = max(0, daily_rate * open_days - booked_units)` (capped against explicit `available_units - booked_units` when set), accounts for `booked_days` in elapsed lead time, and flags `is_estimated=True` + a booking slot gap (`needs_confirmation`) when `capacity_confirmed=False` on a pure rate offering without an explicit open cap.
- **Web UI (`project/web/src/api.ts`, `project/web/src/MarketViews.tsx`)**:
  - Exposed `booked_days`, `booked_units`, and `capacity_confirmed` on `OfferingSpec`, offering creation, offering editing in `#worker/profile`, and `OfferingListSummary`.
- **Tests**: Added `project/feasibility/test_step11_booked_availability.py` verifying `100/day` booked 8/10 days yields `200` open units (driving split/shortfall for `500`), unconfirmed pure-rate uncertainty flagging, and `/api/v1/makers/me/offerings` persistence.

## Verification
- `.\.venv\Scripts\python.exe -m project.db.migrate --smoke` -> applied `005_offering_availability.sql`, Smoke OK
- `.\.venv\Scripts\python.exe -m pytest -v` -> **89 passed** (0 failures)
- `npm.cmd --prefix project/web run build` -> `tsc --noEmit && vite build` built cleanly in `1.09s`
