# Role A Progress Log — API, Persistence, Auth & Web Integration

**Date:** 2026-11-29  
**Owner:** Developer A (Web, API, Auth, Persistence, Integration)

## Summary of Implemented Work

### 1. Dependencies & Local Environment Templates
- Updated [project/requirements.txt](../../project/requirements.txt) to add `psycopg[binary]`, `firebase-admin`, `pytest`, and `httpx`.
- Updated [project/web/package.json](../../project/web/package.json) (and `package-lock.json`) to add `firebase` Web SDK (`^11.6.0`).
- Created local untracked `.env` and `project/web/.env.local` from their `.example` templates so local development starts immediately.

### 2. Database Schema, Seed & Migration CLI
- Added additive migration [project/db/002_marketplace.sql](../../project/db/002_marketplace.sql):
  - Extended `makers` with `display_name`, `craft`, `locality`, `services`, `bio`, `updated_at`.
  - Extended `portfolio_items` with `kind` (`Product` / `Project`), `title`, `created_at`.
  - Extended `requests` with `updated_at`.
  - Added `enquiries` table (`id`, `buyer_uid`, `maker_id`, `kind`, `idea`, `work_id`, `request_id`, `status`, `reply_text`, `indicative_price_lkr`, `terms`, `timing`, `created_at`, `replied_at`) plus indexes.
- Added idempotent seed script [project/db/seed_catalogue.sql](../../project/db/seed_catalogue.sql) for the six pilot workshops (`forge`, `cast`, `wood`, `paint`, `maker-x`, `maker-y`) and their showcase items.
- Added [project/db/migrate.py](../../project/db/migrate.py) (`python -m project.db.migrate --seed --smoke`) to apply migrations, seed catalogue data, optionally upsert buyer/maker Firebase UIDs, and run a Neon read/write smoke check.

### 3. FastAPI Backend (`project/api/` & `project/main.py`)
- [project/api/config.py](../../project/api/config.py): Loads `.env` configuration (`WEB_ORIGIN`, `DATABASE_URL`, `FIREBASE_PROJECT_ID`, `GOOGLE_APPLICATION_CREDENTIALS`, `MODEL_PROVIDER`, `ALLOW_LOCAL_DEV_AUTH`). Local dev token auth is automatically disabled whenever `FIREBASE_PROJECT_ID` is set.
- [project/api/auth.py](../../project/api/auth.py): Verifies Firebase ID tokens via `firebase_admin.auth.verify_id_token` (or `dev:<uid>` tokens strictly in local dev mode), resolves server-side roles (`buyer` / `maker`) and mapped `maker_id` from the database/store, and enforces `require_buyer` and `require_maker` dependencies.
- [project/api/schemas.py](../../project/api/schemas.py): Typed Pydantic v2 HTTP request/response models (accepting both camelCase `makerId`/`workId`/`requestId` and snake_case equivalents on `EnquiryCreate`).
- [project/api/store.py](../../project/api/store.py): Implements `MarketplaceStore` with both `PostgresStore` (Neon via `psycopg`) and `MemoryStore` (seeded fallback when `DATABASE_URL` is unset), enforcing work-to-maker and request-to-buyer ownership checks and single-transition `sent -> replied` updates.
- [project/api/agent_runner.py](../../project/api/agent_runner.py): Orchestrates Discovery (`project.discovery.discover` if present, otherwise `skills.interpret` + showcase IDs fallback) and Feasibility (`project.feasibility.assess` if present, otherwise deterministic fallback), bounding revisions to one retry and preserving `trace`.
- [project/api/routes.py](../../project/api/routes.py) & [project/main.py](../../project/main.py):
  - `GET /api/health` (reports `auth_mode`, `storage_mode`, `model_provider`)
  - `GET /api/v1/dev/accounts` (only enabled when Firebase is unconfigured)
  - `GET /api/v1/me`
  - `GET /api/v1/makers`, `GET /api/v1/makers/{maker_id}`
  - `GET /api/v1/makers/me`, `PATCH /api/v1/makers/me`, `POST /api/v1/makers/me/works`
  - `POST /api/v1/requests`, `GET /api/v1/requests`, `GET /api/v1/requests/{request_id}`, `POST /api/v1/requests/{request_id}/refine`, `POST /api/v1/requests/{request_id}/decision`
  - `POST /api/v1/enquiries`, `GET /api/v1/me/enquiries`, `POST /api/v1/enquiries/{enquiry_id}/reply`
  - Updated CORS in `project/main.py` to allow `PATCH`, `OPTIONS`, and `Authorization` headers.

### 4. React/TypeScript Frontend (`project/web/src/`)
- [project/web/src/firebase.ts](../../project/web/src/firebase.ts): Firebase Web SDK Email/Password auth wrapper activated automatically when `VITE_FIREBASE_*` env vars are populated.
- [project/web/src/api.ts](../../project/web/src/api.ts): Typed HTTP client attaching Bearer tokens to all `/api/v1/*` requests.
- [project/web/src/main.tsx](../../project/web/src/main.tsx), [project/web/src/MarketViews.tsx](../../project/web/src/MarketViews.tsx), [project/web/src/SkillResults.tsx](../../project/web/src/SkillResults.tsx), [project/web/src/style.css](../../project/web/src/style.css):
  - Replaced browser `localStorage` market state with live API calls while preserving `#browse`, `#maker/{id}`, `#sent`, `#worker/profile`, `#worker/showcase`, `#worker/inbox`, and `#sample`.
  - Removed the authority-less workshop selector in `#worker/*`; the workspace now loads strictly from the verified maker's `/api/v1/makers/me`.
  - Added full buyer request creation, refinement, assessment display (candidates, evidence IDs, status, assignments, gaps, trace), simulated decision actions, saved plans list under `#sent`, and maker quotation reply fields (`indicative_price_lkr`, `timing`, `terms`).

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **8 passed** (`project/api/test_api.py` 6 tests + `project/discovery/test_skills.py` 2 tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` succeeded cleanly (`dist/assets/index-BIpVhjE4.js`, 1.19s).

## Pending Credentials / Live Cloud Verification
- Populate `.env` (`DATABASE_URL`, `FIREBASE_PROJECT_ID`, `GOOGLE_APPLICATION_CREDENTIALS`, and optionally `MODEL_PROVIDER=gemini`, `MODEL_ID`, `GEMINI_API_KEY`) and `project/web/.env.local` (`VITE_FIREBASE_*`).
- Run `.\.venv\Scripts\python.exe -m project.db.migrate --seed --smoke --buyer-uid <BUYER_UID> --maker-uid <MAKER_UID> --maker-id wood` to initialize Neon and verify live two-account Firebase + PostgreSQL persistence.
