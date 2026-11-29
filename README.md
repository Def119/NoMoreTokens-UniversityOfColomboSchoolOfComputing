# MakeWise

MakeWise connects buyers who have bespoke manufacturing ideas with verified local craft and production workshops—even when the buyer does not yet know which processes or crafts are required. A write-time indexing agent, a LangGraph 3-agent orchestration pipeline, a deterministic production feasibility solver, and a live booking calendar work together so workshops never overpromise and buyers see realistic costs, timelines, and evidence-backed matches.

Submitted by **NoMoreTokens**, **University of Colombo School of Computing**, for the **Innodata AICatalyst 2026 University Track**.

**Repository:** https://github.com/Def119/NoMoreTokens-UniversityOfColomboSchoolOfComputing

---

## Current Stage — Integrated Full-Stack MVP Complete

All **15 implementation and hardening steps** in [the improvement plan](docs/improvement_plan.md) are complete and verified (`95` passing `pytest` tests + clean TypeScript/Vite production build):

- **Write-Time Catalogue Indexer (Agent 1):** Extracts verified skills, materials, domains, and literal `evidence_quotes` into PostgreSQL `portfolio_skill_tags` with `source_hash` cache invalidation and a **semantic skill-action entailment guard** (e.g., preventing *"Painted a wooden cabinet"* from falsely claiming `Woodworking`).
- **Discovery & Multi-Pathway Decomposition (Agent 2):** Breaks ambiguous requests into OR/AND fabrication pathways, enforces user exclusions (`no resin`), and ranks verified workshops by indexed portfolio history alignment and low-exposure fairness.
- **Deterministic Feasibility Solver (Agent 3):** Validates fixed batch capacities, daily throughput rates (`units/day × open_days`), `custom_est` min–max day ranges, exhaustive single-workshop search, 2-workshop divisible splits, sequential multi-craft collaboration deadlines, and a **strict material-substitution guard** requiring explicit buyer approval.
- **LangGraph 3-Agent Orchestrator:** Coordinates bounded 1-step revision recovery whenever Pass 1 hits `SHORTFALL`, `OVER_BUDGET`, or `DEADLINE_EXCEEDED`, followed by split rechecks and persisted `agent_messages` traces.
- **Two-Sided Marketplace, Bookings & Calendar:**
  - **Buyer Workspace (`#browse`, `#maker/{id}`, `#sent`, `#outcomes`):** Single-row brief composer with `Constraints` and `Refine constraints` modals, clickable pathway cards, a slide-over `Why / Agent Decision Trace` drawer, read-only workshop availability calendars, `Request quote` / `Ask question` modals, and quote acceptance (`Accept Quote & Schedule Dates`).
  - **Workshop Portal (`#worker/profile`, `#worker/showcase`, `#worker/calendar`, `#worker/inbox`):** Studio profile & service offering management (`rate` / `custom_est`, booked buffers), showcase editing with auto-synced skill tags, an interactive monthly **Availability & Project Calendar** (`Block Calendar Dates` + accepted project spans that dynamically subtract overlapping capacity in Agent 3), and enquiry inbox replies.
- **Database & Auth:** Neon PostgreSQL migrations `001`–`006` + idempotent 14-workshop pilot catalogue seed, supporting both Firebase Auth and isolated local dev sessions.

See [the system architecture diagram](docs/architecture.mmd), [MVP product guide](docs/PRODUCT_GUIDE.md), [architecture and stack](docs/ARCHITECTURE.md), and [the improvement plan](docs/improvement_plan.md) for detailed specs and step logs under [docs/progress/](docs/progress/).

---

## Team

| Member | GitHub |
| --- | --- |
| Lehan Munasinghe | [Def119](https://github.com/Def119) |
| Hansaja Kithmal Damasara | [Hansaja1119](https://github.com/Hansaja1119) |
| Bavindu Shamen | [bavindu-hive](https://github.com/bavindu-hive) |
| Abdul Raheem | [abdul6996](https://github.com/abdul6996) |

---

## Benchmark & Ablation Summary

Run offline anytime via `python -m project.evaluation.runner`:

### 4-Way Evaluation (30 Frozen Cases)

| Approach | Status Acc | False-Feasible Safety | Top-3 Match | Feasible Fulfilment | Citation Prec | Exposure Gini | Rev Recovery | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rule_baseline` | 17/30 | 0.571 | 0.567 | 0.562 | 1.000 | 0.538 | 0.000 | 0 |
| `ner_tfidf_cosine` | 19/30 | 0.714 | 0.933 | 0.562 | 1.000 | 0.399 | 0.000 | 0 |
| `single_prompt_gemini` | 23/30 | 0.571 | 0.867 | 0.938 | 1.000 | 0.494 | 0.000 | 30114 |
| `langgraph_3_agent` | 30/30 | 1.000 | 0.833 | 1.000 | 1.000 | 0.440 | 0.000 | 273 |

### Controlled Multi-Agent Ablation Study (34 Cases)

| Ablation Mode | Status Acc | Δ Status Acc | Cloned Top-1 | Δ Cloned-Tiebreaker Rank | Safety Rate | Δ Safety Rate | Rev Recovery | Δ Rev Recovery Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ablation_no_agent1_alignment` | 34/34 (1.000) | +0.000 | 0.500 | -0.500 | 1.000 | +0.000 | 6/12 (0.500) | -0.038 |
| `ablation_no_agent3_solver` | 21/34 (0.618) | -0.382 | 1.000 | +0.000 | 0.786 | -0.214 | 0/0 (0.000) | -0.538 |
| `ablation_no_revision_loop` | 27/34 (0.794) | -0.206 | 1.000 | +0.000 | 1.000 | +0.000 | 0/0 (0.000) | -0.538 |
| `langgraph_3_agent_full` | 34/34 (1.000) | +0.000 | 1.000 | +0.000 | 1.000 | +0.000 | 7/13 (0.538) | +0.000 |

---

## Repository Structure

```text
NoMoreTokens-UniversityOfColomboSchoolOfComputing/
├── README.md
├── docs/
│   ├── Proposal.docx
│   ├── ARCHITECTURE.md
│   ├── architecture.mmd
└── project/
    ├── main.py                  # FastAPI entrypoint
    ├── requirements.txt
    ├── api/                     # Routes, schemas, Firebase/dev auth, Postgres/MemoryStore, LangGraph runner
    ├── contracts/               # Shared Pydantic contracts and example assessment fixture
    ├── db/                      # Migrations 001–006, seed_catalogue.sql, migrate CLI
    ├── discovery/               # Agent 1 indexer, skill entailment guard, Agent 2 discovery & pathways
    ├── evaluation/              # Frozen snapshot, NER/TF-IDF & Gemini baselines, 4-way + ablation runners
    ├── feasibility/             # Agent 3 production solver (rates, est ranges, sequential collabs, bookings)
    └── web/                     # React + TypeScript + Vite SPA (modaled workflow & booking calendar)
```

---

## Quick Start (Local Development)

### 1. Backend API
From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r project\requirements.txt

# Optional (when DATABASE_URL is configured for Neon PostgreSQL):
.\.venv\Scripts\python.exe -m project.db.migrate --seed --smoke

# Start FastAPI on http://localhost:8000
.\.venv\Scripts\python.exe -m uvicorn project.main:app --reload
```

### 2. Frontend Web App
In a second terminal:

```powershell
cd project\web
npm install
npm run dev
```

Open `http://localhost:5173` (uses local dev accounts when Firebase env vars are unset so you can switch seamlessly between Buyer and Workshop Studio accounts).

### 3. Tests, Benchmarks & Production Build

```powershell
# Full unit, API, LangGraph, Postgres & ablation test suite (95 tests)
.\.venv\Scripts\python.exe -m pytest -v

# 4-way evaluation & controlled ablation Markdown tables
.\.venv\Scripts\python.exe -m project.evaluation.runner

# Frontend TypeScript check + Vite production build
npm.cmd --prefix project/web run build
```

---

## Proposal & Reference Documents

- [Project proposal](docs/Proposal.docx) — plain-language problem statement, solution, scope, and evaluation plan.
- [System architecture diagram (Mermaid)](docs/architecture.mmd) — end-to-end data, write-time indexing, and query-time LangGraph diagram.
- [Improvement plan & step checklist](docs/improvement_plan.md) — completed Steps 1–15 with per-step logs in [docs/progress/](docs/progress/).
- [MVP product guide](docs/PRODUCT_GUIDE.md) — screen behavior, buyer-to-workshop enquiries, API contracts, and acceptance cases.
- [Developer workflow & handoff](docs/DEV_PLAN_FLOW.md) · [Foundation quick start](docs/FOUNDATION_HANDOFF.md).
