# MakeWise project details (Updated — Implemented System)

> This document updates [PROJECT_DETAILS.md](PROJECT_DETAILS.md) with the complete built architecture, hard safety guards, live booking calendar, modal-driven web experience, and verified benchmark results. The original proposal baseline remains preserved in [PROJECT_DETAILS.md](PROJECT_DETAILS.md).

## Submission

- **Hackathon:** Innodata AICatalyst 2026, University Track.
- **Team:** NoMoreTokens.
- **University:** University of Colombo School of Computing.
- **Repository:** https://github.com/Def119/NoMoreTokens-UniversityOfColomboSchoolOfComputing
- **Current Stage:** Integrated Full-Stack MVP implemented and verified (`95` passing `pytest` tests, clean TypeScript + Vite build, Neon PostgreSQL schema `001`–`006` with 14-workshop seeded pilot catalogue).
- **Domain:** Manufacturing sourcing, custom production planning, and scheduling. Logistics remains a planned future extension.

## Team members

| Member | GitHub |
| --- | --- |
| Lehan Munasinghe | [Def119](https://github.com/Def119) |
| Hansaja Kithmal Damasara | [Hansaja1119](https://github.com/Hansaja1119) |
| Bavindu Shamen | [bavindu-hive](https://github.com/bavindu-hive) |
| Abdul Raheem | [abdul6996](https://github.com/abdul6996) |

---

## Evolution from Original Proposal to Built Architecture

While the original proposal planned two query-time agents, real testing surfaced critical production gaps (prompt bloat, substring false positives like `"painted on wood"`, over-optimistic capacity math, combined handoff deadline misses, and silent material swaps). The implemented system extends the original vision into a **Write-Time Indexer + LangGraph 3-Agent Architecture**:

1. **Agent 1 — Write-Time Catalogue & Portfolio Indexer (`project/discovery/indexer.py`)**
   - Triggers when a workshop saves or updates its profile, showcase works, or service offerings.
   - Extracts normalized skills, materials, domains, keywords, and exact verbatim `evidence_quotes` into PostgreSQL `portfolio_skill_tags` with `source_hash` cache invalidation so unchanged items never re-trigger indexing.
   - Enforces a **Semantic Skill-Action Entailment Guard** (`verify_skill_entailment`): rejects literal substring quotes whose verb finishes a passive substrate rather than fabricating it (e.g., `"Painted a wooden cabinet"` supports `Painting`, never `Woodworking`).
2. **Agent 2 — Semantic Discovery & Multi-Pathway Planner (`project/discovery/discover_agent.py`, `pathways.py`)**
   - Decomposes open-ended ideas into **OR and AND fabrication pathways** (for example, alternative metal, wood, acrylic, or multi-craft routes).
   - Filters out explicit user exclusions (`no resin`, `without acrylic`) and scores eligible studios using indexed history alignment (`Project` works weighted higher than `Product` and profile tags) plus low-exposure fairness.
3. **Agent 3 — Deterministic Production Feasibility & Guardrail Solver (`project/feasibility/assess_agent.py`)**
   - Separates LLM/semantic interpretation from deterministic math and constraint checks:
     - **Rate vs. Bespoke (`custom_est`) Capacity:** Evaluates `daily_rate × open_days − booked_units` alongside `custom_est` `(min, max)` lead-day windows, flagging unconfirmed pure-rate slots as `needs_confirmation`.
     - **Booking Calendar Overlap Accounting:** Subtracts overlapping active `project_bookings` spans (`accepted`, `in_progress`, `blocked`) from open production days and committed units.
     - **Sequential Multi-Craft Timing:** Enforces `sum(stage_lead_days) <= deadline_days` (unless explicit `parallel_stages=True`) rather than checking each stage in isolation.
     - **Exhaustive Single-Workshop & Two-Studio Splits:** Checks all eligible workshops for full-order fulfilment before splitting `divisible=True` orders across up to two compatible same-skill studios.
     - **Strict Material Constraint Guard:** Blocks silent `feasible` statuses whenever a pathway or revision substitutes away from a firm buyer material requirement (e.g., *brass → acrylic*), forcing `needs_confirmation` and `requires_buyer_approval=True`.
4. **LangGraph Orchestrator (`project/api/graph_runner.py`)**
   - Coordinates Agent 2 discovery, verified ID/evidence sanitization, Agent 3 feasibility checks, split quality/cost rechecks (`recheck_split`), and a bounded 1-step revision loop when Pass 1 hits `SHORTFALL`, `OVER_BUDGET`, or `DEADLINE_EXCEEDED`, persisting full `agent_messages` traces per run.

---

## Implemented Scoring & Matching Rules

Mandatory constraints are filtered before scoring: explicit user exclusions, material compatibility (keeping specific sub-materials like `brass` vs. `steel` distinct unless requested broadly), capacity unit match, and known lead times. Missing prices, capacities, reviews, or dates remain `None` and trigger explicit gaps / `needs_confirmation`.

| Criterion | Weight | Implemented Signal |
| --- | ---: | --- |
| Workmanship and fit | 30% | Skill match + indexed portfolio history alignment & evidence depth |
| Affordability | 20% | Workshop unit price against buyer budget & batch size |
| Capacity and lead time | 20% | Available open units/rate vs. quantity and deadline window |
| Reputation and reliability | 15% | Verified ratings & review counts (neutral baseline when unrated) |
| Local accessibility | 10% | Proximity / Colombo locality distance |
| Opportunity balance | 5% | Exposure-inverse boost helping newer qualified studios get seen |

---

## Implemented Platform Capabilities

- **Database Persistence (`project/db/`):** PostgreSQL schema migrations `001` through `006` (`accounts`, `makers`, `portfolio_items`, `maker_offerings`, `portfolio_skill_tags`, `requests`, `runs`, `enquiries`, `project_bookings`) plus an idempotent 14-workshop Colombo pilot seed, with seamless fallback to `MemoryStore` when `DATABASE_URL` is unset.
- **Role-Based Access & Isolation (`project/api/`):** Supports Firebase Auth ID tokens (`firebase_admin`) and isolated local dev demo sessions (`Demo Buyer`, `Second Buyer`, `Kotte Wood Studio`, `Brush House`, `Loom Lane`). Buyers can only read/refine their own requests; makers receive only enquiries addressed to their studio.
- **End-to-End Booking & Calendar Workflow:**
  1. Buyers explore ideas, inspect pathway trade-offs and agent traces, check studio availability calendars (`#maker/{id}`), and send `Information` or `Quotation` enquiries via modal dialogs.
  2. Studios manage profiles, `rate`/`custom_est` offerings, showcase works, manual date blocks (`#worker/calendar`), and reply to client requests (`#worker/inbox`) using focused modals.
  3. Buyers accept replied quotes via **`Accept Quote & Schedule Dates`** (`POST /api/v1/enquiries/{id}/accept`), locking in `[start_date, end_date]` and `reserved_units` on the workshop's calendar and dynamically reducing open capacity in subsequent feasibility runs.
- **Progressive-Disclosure Web UI (`project/web/`):** Stepped buyer flow (`Describe idea → Compare pathways → Contact workshop → Schedule dates`), accessible `Modal` / `SlideDrawer` components, and an `Outcomes` dashboard reporting exposure Gini fairness and conversion metrics.

---

## Observed Evaluation & Ablation Results

Evaluated offline using `python -m project.evaluation.runner` across `rule_baseline`, `ner_tfidf_cosine`, recorded `single_prompt_gemini` (`gemini-flash-lite-latest`), `langgraph_3_agent`, and 4 controlled ablation modes:

### 4-Way Benchmark (30 Frozen Cases)

| Approach | Status Acc | False-Feasible Safety | Top-3 Match | Feasible Fulfilment | Citation Prec | Exposure Gini | Tokens | Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rule_baseline` | 17/30 | 0.571 | 0.567 | 0.562 | 1.000 | 0.538 | 0 | ~0.9 |
| `ner_tfidf_cosine` | 19/30 | 0.714 | 0.933 | 0.562 | 1.000 | 0.399 | 0 | ~3.9 |
| `single_prompt_gemini` | 23/30 | 0.571 | 0.867 | 0.938 | 1.000 | 0.494 | 30,114 | ~0.7 (replay) |
| `langgraph_3_agent` | **30/30** | **1.000** | 0.833 | **1.000** | **1.000** | 0.440 | **273** | ~96.5 |

### Controlled Multi-Agent Ablation Study (34 Cases)

| Ablation Mode | Status Acc | Δ Status Acc | Cloned Top-1 | Δ Cloned-Tiebreaker Rank | Safety Rate | Δ Safety Rate | Rev Recovery | Δ Rev Recovery Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ablation_no_agent1_alignment` | 34/34 (1.000) | +0.000 | 0.500 | **-0.500** | 1.000 | +0.000 | 6/12 (0.500) | -0.038 |
| `ablation_no_agent3_solver` | 21/34 (0.618) | **-0.382** | 1.000 | +0.000 | 0.786 | **-0.214** | 0/0 (0.000) | -0.538 |
| `ablation_no_revision_loop` | 27/34 (0.794) | **-0.206** | 1.000 | +0.000 | 1.000 | +0.000 | 0/0 (0.000) | **-0.538** |
| `langgraph_3_agent_full` | **34/34 (1.000)** | +0.000 | **1.000** | +0.000 | **1.000** | +0.000 | **7/13 (0.538)** | +0.000 |

- **Agent 1 removal** drops cloned-profile tiebreaker precision from `1.000` to `0.500` (`Δ = -0.500`).
- **Agent 3 solver removal** drops false-feasible safety from `1.000` to `0.786` (`Δ = -0.214`) and status accuracy by `-0.382`.
- **Revision-loop removal (`max_retries=0`)** drops Pass-2 recovery from `7/13 (0.538)` to `0` (`Δ = -0.538`) and overall accuracy by `-0.206`.

---

## Remaining Scope & Future Work

- **Payments, Escrows & Live Logistics:** Automated courier dispatch, escrow checkout, live map routing, and external payment gateways remain outside this MVP scope.
- **External Calendar Sync & Notifications:** Email/SMS notifications on enquiry replies and bi-directional external calendar sync can build cleanly on top of the existing `enquiries` and `project_bookings` tables.
