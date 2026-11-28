# Role A Progress Log — Phase 1 Foundation & Phase 2 API/Web Integration

**Date:** 2026-11-29  
**Owner:** Developer A (Web, API, Auth, Persistence, Integration)  
**Branch:** `phase-1/foundation` (synced with `main` at `c5ea3ab`)

---

## Part 1 — What Was Established in Phase 1 (Foundation Baseline)

Phase 1 established the runnable vertical slice, shared contracts, cloud identity/database setup, and startup targets for parallel development by Roles A, B, and C:

1. **Shared Contracts & Synthetic Fixture**
   - [project/contracts/models.py](../../project/contracts/models.py): Froze Pydantic v2 domain types (`Brief`, `Maker`, `Candidate`, `DiscoveryResult`, `Assignment`, `Assessment`, `SamplePlan`) and agent boundary protocols (`Discover` and `Assess`) using `None` for missing measurements and integer LKR amounts.
   - [project/contracts/example.json](../../project/contracts/example.json): Synthetic 200-cotton-bag split scenario (`120` from `maker-x` + `80` from `maker-y` = `LKR 134,000` within 14 days) used as the shared contract test fixture.

2. **Base Database Schema & Server-Side Roles**
   - [project/db/001_foundation.sql](../../project/db/001_foundation.sql): Defined the core PostgreSQL tables (`accounts`, `makers`, `portfolio_items`, `requests`, `runs`).
   - Provisioned live Neon PostgreSQL and Firebase Authentication (Email/Password), created the two demo accounts (`buyer@makewise.test` → `aVN5HYrEkZcfURnQo4SwPlcvQZQ2`, `wood@makewise.test` → `4wYns17iAaPESmCGusUWuv0v1Ys1`), and mapped their server-side roles (`buyer` and `maker -> wood`) in `accounts` and `makers`.

3. **FastAPI + React/Vite Local Startup & Initial Endpoints**
   - Backend entrypoint [project/main.py](../../project/main.py) running on `http://localhost:8000` via `python -m uvicorn project.main:app --port 8000` serving `GET /api/health`, `GET /api/v1/example`, and `POST /api/v1/discovery/skills` (offline `fixture` rules or live `gemini` adapter in [project/discovery/skills.py](../../project/discovery/skills.py)).
   - Frontend client (`project/web/`) running on `http://localhost:5173` via `npm --prefix project/web run dev`, consuming `/api/v1/example` at `#sample` ([SampleOrder.tsx](../../project/web/src/SampleOrder.tsx)) and `/api/v1/discovery/skills` alongside the hash-routed preview screens (`#browse`, `#maker/{id}`, `#sent`, `#worker/*`).
   - Environment templates `.env.example` and `project/web/.env.example` copied to untracked local `.env` and `project/web/.env.local`.

---

## Part 2 — How Both Servers Work Together & `/api/v1` Architecture

MakeWise runs as two separate local/deployed processes that communicate over HTTP+JSON:

1. **Web Client Server (`http://localhost:5173`, Vite + React + TypeScript)**
   - Serves the single-page hash-routed UI (`#browse`, `#maker/{id}`, `#sent`, `#worker/profile`, `#worker/showcase`, `#worker/inbox`, `#sample`).
   - Reads `VITE_API_BASE_URL` (default `http://localhost:8000`) and `VITE_FIREBASE_*` from `project/web/.env.local`.
   - When Firebase config is present ([firebase.ts](../../project/web/src/firebase.ts)), users sign in with Email/Password via the Firebase Web SDK; [api.ts](../../project/web/src/api.ts) attaches the resulting Firebase ID token as `Authorization: Bearer <token>` on API calls.
   - When Firebase config is absent, it uses explicit local dev tokens (`dev:<uid>`) from `GET /api/v1/dev/accounts` so ownership and role checks still operate locally.

2. **API Server (`http://localhost:8000`, FastAPI + Uvicorn)**
   - **CORS ([project/main.py](../../project/main.py)):** Restricts browser origins to `WEB_ORIGIN` (from `.env`) and allows `GET`, `POST`, `PATCH`, `OPTIONS` with `Content-Type` and `Authorization` headers.
   - **Auth & Role Resolution ([auth.py](../../project/api/auth.py)):** Extracts the Bearer token. When `FIREBASE_PROJECT_ID` is set, verifies the token via `firebase_admin.auth.verify_id_token` (disabling local `dev:` tokens). Looks up the verified `uid` in Neon's `accounts` table (joined with `makers.owner_uid`) to resolve `role` (`buyer` or `maker`) and `maker_id` strictly on the server—browser inputs never convey authority.
   - **Persistence ([store.py](../../project/api/store.py)):** Uses `PostgresStore` (Neon via `psycopg`) when `DATABASE_URL` is configured, or the seeded `MemoryStore` fallback in offline tests.
   - **Two-Agent Orchestration ([agent_runner.py](../../project/api/agent_runner.py)):** On `POST /api/v1/requests` or `/refine`, maps catalogue records into contract `Maker` objects and executes Discovery (`project.discovery.discover` if available, else `skills.interpret` + showcase IDs) followed by Feasibility (`project.feasibility.assess` if available, else deterministic constraint checks). If Discovery finds no candidates, it returns clarifying `questions`. If Feasibility returns `infeasible`, Discovery is invoked once more with `feedback` (bounded single retry) before a final Feasibility check, recording each step in `trace`.

### `/api/v1` Endpoint Reference ([routes.py](../../project/api/routes.py))

| Group | Endpoint | Access | Behavior |
| --- | --- | --- | --- |
| **Health & Session** | `GET /api/health` | Public | Reports `status`, `auth_mode`, `storage_mode`, and `model_provider`. |
| | `GET /api/v1/me` | Signed-in user | Returns verified `uid`, `email`, server `role`, mapped `maker_id`, and `auth_mode`. |
| | `GET /api/v1/dev/accounts` | Local dev only | Lists demo accounts; returns `404` when Firebase is configured. |
| **Public Catalogue** | `GET /api/v1/makers` | Public | Searches workshops and showcase items by `q` and `kind` (`All` / `Product` / `Project`). |
| | `GET /api/v1/makers/{maker_id}` | Public | Returns one workshop's public profile and showcase works (excludes private enquiries/requests). |
| | `POST /api/v1/discovery/skills` | Public | Breaks an idea into skill steps and cites matching workshop/work evidence quotes. |
| | `GET /api/v1/example` | Public | Serves the synthetic `200`-bag split fixture (`project/contracts/example.json`). |
| **Maker Workspace** | `GET /api/v1/makers/me` | Maker only | Loads only the workshop mapped to the maker's verified UID. |
| | `PATCH /api/v1/makers/me` | Maker only | Updates `display_name`, `craft`, `locality`, `services`, and `bio`. |
| | `POST /api/v1/makers/me/works` | Maker only | Publishes a new `Product` or `Project` with a stable ID visible in buyer search. |
| **Buyer Requests** | `POST /api/v1/requests` | Buyer only | Runs Discovery → Feasibility on a `Brief`, persists request + run + `trace`. |
| | `GET /api/v1/requests` | Buyer only | Lists the signed-in buyer's own saved briefs and plans. |
| | `GET /api/v1/requests/{id}` | Buyer owner | Reopens a request (`403` for any other buyer). |
| | `POST /api/v1/requests/{id}/refine` | Buyer owner | Merges clarifications/budget/deadline updates, re-runs pipeline, appends to `trace`. |
| | `POST /api/v1/requests/{id}/decision` | Buyer owner | Persists simulated `quote_requested` or `approved` decision on the latest run. |
| **Two-Sided Enquiries** | `POST /api/v1/enquiries` | Buyer only | Sends an `Information` or `Quotation` enquiry to one `makerId` with brief snapshot and optional `workId` (verified to belong to recipient) / `requestId` (verified to belong to buyer). |
| | `GET /api/v1/me/enquiries` | Buyer or Maker | Buyers see sent enquiries; makers see only enquiries addressed to their `maker_id`. |
| | `POST /api/v1/enquiries/{id}/reply` | Recipient Maker | Saves reply (`reply_text`, optional `indicative_price_lkr`, `terms`, `timing`) and transitions `sent` → `replied` (`403` for other makers, `409` if already replied). |

---

## Part 3 — Summary of Phase 2 Role A Implementation Work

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
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` succeeded cleanly (`dist/assets/index-BIpVhjE4.js`, 1.05s).
- `.\.venv\Scripts\python.exe -m project.db.migrate --seed --smoke --buyer-uid aVN5HYrEkZcfURnQo4SwPlcvQZQ2 --maker-uid 4wYns17iAaPESmCGusUWuv0v1Ys1 --maker-id wood`: Applied `001_foundation.sql` and `002_marketplace.sql`, seeded 6 makers and 9 portfolio items, and upserted buyer/maker roles in Neon (`makers=6, portfolio_items=9, accounts=2`).
- Credential & live Neon read/write check: Verified Firebase Admin SDK initialization and both Firebase Auth users (`buyer@makewise.test`, `wood@makewise.test`), verified matching `FIREBASE_PROJECT_ID` and `project/web/.env.local` Firebase config, and verified `PostgresStore` read/write/cleanup against Neon (`requests` + `runs`).

## Optional / Next Live Checks
- In `.env`, `GEMINI_API_KEY` is set while `MODEL_PROVIDER=fixture` and `MODEL_ID` is empty; set `MODEL_PROVIDER=gemini` and `MODEL_ID=gemini-2.5-flash` (or your chosen Gemini model) when ready to test live LLM interpretation.
- Start the API and Vite dev server and sign in as `buyer@makewise.test` and `wood@makewise.test` to rehearse the two-account browser handoff against Neon.
