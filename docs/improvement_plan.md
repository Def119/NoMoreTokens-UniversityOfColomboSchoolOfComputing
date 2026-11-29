# MakeWise Architectural & Multi-Agent Improvement Plan

**Target Branch:** `phase-1/foundation` → improvement sprint  
**Scope:** Evolving the MakeWise MVP from a 2-step Python pipeline over static workshop snapshots into a **LangGraph-orchestrated 3-agent architecture** featuring write-time tag indexing, rate-based and estimated (`est`) service capacities, alternative fabrication pathway decomposition, and portfolio-history alignment scoring.

---

## 1. Executive Summary & Target Vision

MakeWise connects buyers who have custom or uncertain manufacturing ideas with local small-scale workshops and artisans. This plan upgrades the current system to support four core capabilities cleanly:

1. **Realistic Workshop Capacity & Estimation (`rate` + `est`):** Workshops declare throughput rates (e.g., `100 tote bags/day` → `~1,000 bags in 10 days`) for repeatable items **and** estimated min–max day ranges (`est`, e.g., `7–14 days est`) for bespoke craft work where duration depends on complexity.
2. **Alternative Pathway Decomposition (`OR` + `AND` Skill Routes):** A natural-language brief like *"a custom-made shiny award"* is decomposed into feasible material/process routes (e.g., *Polished Acrylic*, *Brushed Steel/Brass*, or *Combined Metal Base + Acrylic Plaque*), surfacing workshops that cover **1, 2, or all** skills so the buyer can compare and pick a direction.
3. **Portfolio-History Alignment Scoring:** Two cloned workshops with identical declared skills are differentiated by how deeply their past portfolio `Project` and `Product` history aligns with the buyer's exact domain, finish, and object type.
4. **Write-Time Tag Indexing (Zero Query-Time Token Bloat):** When workers publish or edit profiles, services, or showcase items, an indexing agent extracts canonical skill, process, material, and domain tags with verified evidence quotes—preventing large portfolios from flooding query-time LLM prompts.

---

## 2. Current Implementation vs. Target State Inventory

Every existing file and verified capability in the codebase is mapped below against what needs to be built.

| Area | Already Built & Verified | Gaps to Address |
| --- | --- | --- |
| **Contracts** ([models.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/models.py)) | `Brief`, `Maker`, `Candidate`, `DiscoveryResult`, `Assignment`, `Assessment`, `SamplePlan`, `Discover`/`Assess` protocols; integer LKR and `None` unknowns. | Single `available_units`/`lead_days` per maker; `DiscoveryResult` lacks structured `pathways`, `uncovered_tasks`, or `exclusions`; `Assessment` returns one flat `assignments` list instead of selectable pathways; no `est` range or rate-per-day fields. |
| **Database** ([001_foundation.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/001_foundation.sql), [002_marketplace.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/002_marketplace.sql), [seed_catalogue.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/seed_catalogue.sql)) | Neon PostgreSQL schema (`accounts`, `makers`, `portfolio_items`, `requests`, `runs`, `enquiries`) and `PostgresStore` CRUD/ownership enforcement. | Neon only seeds **6** makers while `PILOT_CATALOGUE` has **14**; `makers.capabilities` only models one offering per workshop; no persisted `portfolio_skill_tags` table; `runs.trace` is flat `list[str]` rather than structured agent transitions. |
| **Agent Orchestration** ([agent_runner.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/agent_runner.py)) | Calls `project.discovery.discover`, `project.feasibility.assess`, and `project.discovery.recheck_split` with a 1-retry guard and evidence ID sanitization. | Plain Python function (no LangGraph state machine); Pass 2 `feedback` in `discover()` only appends text without expanding/pivoting candidates; `to_contract_catalogue()` only passes `m.works[0]` to Discovery; redundant `_fallback_*` helpers remain. |
| **Discovery & Indexing** ([discover_agent.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/discover_agent.py), [catalogue.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/catalogue.py), [model_adapter.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/model_adapter.py)) | `discover()`, mandatory material/unit/deadline filters, 6-criteria proposal weights (`30/20/15/20/10/5`), `recheck_split()`, 14-profile `PILOT_CATALOGUE`, offline `index_tags()`, and validated Gemini adapter (`gemini-flash-lite-latest`). | Treats all decomposed skills as simultaneous `AND`; cannot rank deep domain portfolio history above generic skill matches when skills tie; `index_tags()` is offline-only and not wired to Neon publish/edit events; `exposure_count` is hardcoded rather than dynamic. |
| **Feasibility** ([assess_agent.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/feasibility/assess_agent.py)) | Deterministic capacity/deadline/budget checks, same-skill 2-maker split optimization, sequential collaboration stage ordering, `assess_with_revision()`, and honest `needs_confirmation` on `None`. | Uses fixed `available_units` rather than `units_per_day * deadline_days` or `est` min–max ranges; evaluates only one merged candidate pool instead of ranking multiple selectable pathways. |
| **Evaluation** ([runner.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/runner.py), [frozen_inputs.json](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/frozen_inputs.json)) | Frozen 14-maker / 24-case snapshot (`b4e0599e1773`), rule baseline, and 55 passing tests. | `_run_single_agent` is currently a greedy Python stub rather than a real single-prompt Gemini run; no TF-IDF/NER cosine baseline benchmark yet; no Gini/false-feasible safety metric. |
| **Web Client** ([MarketViews.tsx](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/MarketViews.tsx), [main.tsx](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/main.tsx)) | Two-account Firebase Auth UI, `#browse`, `#maker/{id}`, `#sent`, `#worker/*`, `#outcomes`, `#sample`, and stateless `/api/v1/discovery/plan`. | Makers cannot edit per-offering capacity, `units_per_day`, `lead_days`/`est`, or price in `#worker/profile`; buyer UI displays one `Assessment` box rather than selectable pathways (1-skill / 2-skill / combined); dead `SkillResults.tsx` & `market.ts` files remain. |

---

## 3. Target Architecture & Agentic Methodology

### Why 3 Agents in LangGraph (and Why Not 1, Raw NER/Cosine, or 4+)

1. **Why not pure NER + Cosine Similarity:**
   - Confuses **substrate/material mentions with making processes** (*"painted finish on a wooden board"* matches *"wood"* for a painter who cannot build shelves).
   - Cannot decompose intent with zero keyword overlap (*"shiny award"* → acrylic vs. steel vs. brass + engraving) into **selectable `OR` / `AND` pathways**.
   - Ignores negations (*"no resin"*), capacity rates, `est` ranges, splits, and `None` safety.
2. **Why not a Single-Prompt LLM Agent:**
   - Conflates proposal with verification: routinely invents unconfirmed quotes, miscalculates batch splits, or claims infeasible tight deadlines are workable.
3. **Why 3 Specialized Agents in a LangGraph `StateGraph`:**
   Each agent has a **separate lifecycle, failure mode, and state boundary**:
   - **Agent 1 — Catalogue Indexer Agent (Write-Time / Publish-Time):** Runs asynchronously/synchronously on `POST /makers/me/works`, `PATCH /makers/me`, and `POST /makers/me/offerings`. Extracts canonical `skills`, `processes`, `materials`, `domain_tags` (e.g., `award`, `trophy`, `cafe_shelving`, `tote_bag`), and exact substring `evidence_quote`s into `portfolio_skill_tags`, invalidating stale tags via `source_hash`.
   - **Agent 2 — Brief Decomposition & Portfolio-Alignment Agent (Read-Time LangGraph Node):** Decomposes buyer requirements into **alternative fabrication pathways** (1-skill, 2-skill, and full multi-skill routes) plus exclusions, retrieves matching workshops via **indexed tags** in Neon (zero raw portfolio prompt bloat), and scores makers using **portfolio-history alignment** + dynamic exposure. Also runs **semantic split quality rechecks**.
   - **Agent 3 — Production Feasibility & Estimation Agent (Deterministic LangGraph Node + Revision Driver):** Computes **rate-based** (`units_per_day * deadline_days`) and **estimated range** (`est_min_days`–`est_max_days`) capacity per pathway, evaluates single/split/collaboration allocations, and emits typed `RejectionReason`s (`SHORTFALL`, `DEADLINE_EXCEEDED`, `OVER_BUDGET`, `MATERIAL_MISMATCH`) onto LangGraph's conditional edge to trigger **at most 1 real, strategy-changing revision** back to Agent 2.
4. **Why not 4+ Agents right now:**
   - UI formatting, quote substring checking, and ownership verification belong in deterministic code—not LLM agents.
   - A **4th Agent (Logistics & Inter-Workshop Handoff Estimator)** can be added cleanly as one additional deterministic/routing node after Agent 3 once Colombo delivery zones and pickup costs are added to workshop profiles.

### Architecture Comparison (Current vs. Proposed)

```mermaid
flowchart TD
    subgraph WritePath["Write-Time Indexing (Agent 1 · New)"]
        M["Maker Profile / Offering / Showcase Edit"] --> H["Compute source_hash"]
        H --> A1["Agent 1: Catalogue Indexer (Gemini or Fixture)"]
        A1 --> V["Verify exact substring quotes + invalidate stale tags"]
        V --> DB1["Neon: maker_offerings + portfolio_skill_tags"]
    end

    subgraph ReadPath["Query-Time LangGraph StateGraph (Agents 2 & 3)"]
        B["Buyer Requirement Brief"] --> N1["Agent 2a: Decompose Brief into Pathways (OR/AND) + Constraints"]
        N1 -->|Missing critical clarity| Q["Ask Clarification Questions"]
        N1 -->|Pathways ready| N2["Agent 2b: Indexed Tag Lookup + Portfolio History Scoring"]
        DB1 --> N2
        N2 --> N3["Agent 3: Rate/Est Feasibility Solver (Per Pathway)"]
        N3 -->|Infeasible + retry_count == 0| R["Typed RejectionReason (SHORTFALL / DEADLINE / BUDGET)"]
        R -->|Conditional Edge: 1 Bounded Retry| N2
        N3 -->|Split proposed| N4["Agent 2c: Split Quality & Consistency Recheck"]
        N4 --> OUT["Selectable Pathways + Assessment + Typed Agent Trace"]
        N3 -->|Feasible / Needs Confirmation / Retry Exhausted| OUT
    end
```

---

## 4. Concrete Architecture, Schema & API Changes

### A. Database Migration (`project/db/003_offerings_and_indexing.sql`)
1. **`maker_offerings` table** (replaces single-blob limitation of `makers.capabilities` while keeping `makers.capabilities` synced for backward compatibility):
   - `id`, `maker_id` (FK → `makers.id`), `title`, `skill`, `material`, `unit`
   - `capacity_mode` (`'rate'` | `'fixed'` | `'custom_est'`)
   - `units_per_day` (`integer`, nullable — e.g. `100` bags/day)
   - `available_units` (`integer`, nullable — fixed stock/slot cap)
   - `lead_days_min` (`integer`, nullable) and `lead_days_max` (`integer`, nullable — enables `"7–14 days est"`)
   - `is_estimated` (`boolean` default `false`)
   - `unit_price_lkr` (`integer`, nullable)
   - `min_order_qty` (`integer` default `1`)
2. **`portfolio_skill_tags` table** (write-time index):
   - `id`, `maker_id` (FK), `work_id` (FK → `portfolio_items.id`, nullable for bio/services), `canonical_skill`, `process_tags` (`text[]`), `material_tags` (`text[]`), `domain_tags` (`text[]`, e.g., `award`, `trophy`, `cafe_wall`), `evidence_quote` (`text`), `evidence_type` (`'demonstrated_work'` | `'declared_bio'`), `source_hash` (`text`), `stale` (`boolean` default `false`), `indexed_at` (`timestamptz`).
   - Add GIN indexes on `process_tags`, `material_tags`, `domain_tags`, and `canonical_skill`.
3. **Structured Trace & Exposure Tracking:**
   - Add `agent_messages` (`jsonb`) to `runs` storing typed `AgentEvent` objects (`from_agent`, `to_agent`, `action`, `reason_code`, `latency_ms`).
   - Compute dynamic `candidate_appearances` from `runs` (or a materialized counter) so the `5%` Opportunity Balance score adapts live.

### B. Contract Extensions ([project/contracts/models.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/models.py))
Add backward-compatible optional fields / new models without breaking `example.json`:
- `OfferingSpec`: `offering_id`, `maker_id`, `skill`, `material`, `unit`, `capacity_mode`, `units_per_day`, `available_units`, `lead_days_min`, `lead_days_max`, `is_estimated`, `unit_price_lkr`, `min_order_qty`.
- `PathwaySpec`: `pathway_id`, `label` (e.g., `"Option A: Polished Acrylic Award"`, `"Option B: Brushed Metal + Acrylic Combo"`), `required_skills: list[str]`, `optional_materials: list[str]`, `covered_skills: list[str]`, `uncovered_skills: list[str]`, `candidates: list[Candidate]`, `assessment: Assessment | None`.
- `RejectionReason`: `code` (`"SHORTFALL" | "DEADLINE_EXCEEDED" | "OVER_BUDGET" | "MATERIAL_MISMATCH" | "UNCOVERED_SKILL"`), `detail`, `blocked_maker_ids: list[str]`, `shortfall_units: int | None`.
- Extend `DiscoveryResult` with optional defaults: `pathways: list[PathwaySpec] = []`, `uncovered_tasks: list[str] = []`, `exclusions: list[str] = []`.
- Extend `Candidate` with optional defaults: `history_alignment_score: float = 0.0`, `matched_project_count: int = 0`, `score_breakdown: dict[str, float] = {}`.
- Extend `Assessment` with optional defaults: `is_estimated: bool = False`, `estimated_days_range: tuple[int, int] | None = None`, `selectable_options: list[PathwaySpec] = []`.

### C. Portfolio-History Alignment Scoring Matrix
When two workers share the exact same declared skill (including cloned profiles differing only in past projects), Agent 2 computes `workmanship_fit` (`30%` total weight) as:
$$\text{workmanship\_fit} = 0.35 \cdot \text{skill\_match} + 0.40 \cdot \text{domain\_history\_alignment} + 0.25 \cdot \text{demonstrated\_evidence\_depth}$$
- **`domain_history_alignment`:** Jaccard/overlap weighted match between decomposed query domain/object tags (`award`, `trophy`, `glossy_finish`, `cafe_shelving`) and historical `Project` `domain_tags` in `portfolio_skill_tags` (weighting completed `Project` evidence `1.5×` higher than generic `Product` entries and `2.0×` higher than bio-only claims).
- **Result:** If Worker A and Worker B are cloned with identical skills (`Metalwork`, `Acrylic`) and capacities, Worker A (who previously built 3 custom awards/trophies) strictly outranks Worker B (who previously built industrial steel brackets).

### D. Real Feedback-Driven LangGraph Loop
- **Pass 1:** Agent 2 selects the primary top-ranked route per pathway (e.g., fastest/highest-alignment single workshop first for batch jobs, or primary craft path).
- **Conditional Edge (`should_revise`):** Only triggers if a pathway returns `infeasible` and `retry_count == 0`:
  - `SHORTFALL` → Agent 2 expands that pathway to compatible overflow partners (`divisible=True`) for a 2-maker split.
  - `DEADLINE_EXCEEDED` → Agent 2 swaps in lower-lead-time workshops or promotes an alternative faster material pathway (e.g., *Acrylic* `5d` instead of *Cast Brass* `14d`).
  - `OVER_BUDGET` → Agent 2 relaxes material/tier preference to lower-cost workshops.
- Maximum retries strictly bounded to `1`.

---

## 5. Step-by-Step Implementation Roadmap

- [x] **Step 1 — Dependencies, Contracts & Database Migration (`003_offerings_and_indexing.sql`)**
  - [x] Add `langgraph>=0.3` and `langchain-core>=0.3` to [project/requirements.txt](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/requirements.txt).
  - [x] Write `project/db/003_offerings_and_indexing.sql` (`maker_offerings`, `portfolio_skill_tags`, `runs.agent_messages`) and sync all **14** pilot profiles (including corrected `maker-x:batch` wording and sample `rate`/`est` offerings) into [seed_catalogue.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/seed_catalogue.sql) and `MemoryStore`.
  - [x] Add backward-compatible contract extensions (`OfferingSpec`, `PathwaySpec`, `RejectionReason`, `score_breakdown`, `is_estimated`) in [models.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/models.py).
  - **Deliverable & Gate:** `migrate.py --seed --smoke` passes on Neon; all 55 existing tests remain green.

- [x] **Step 2 — Build Agent 1: Write-Time Catalogue Indexer (`project/discovery/indexer.py`)**
  - [x] Implement `extract_and_verify_tags(maker_text, work)` supporting both `MODEL_PROVIDER=gemini` (`gemini-flash-lite-latest`) and offline `fixture` extraction, validating every `evidence_quote` as a literal substring of the source text.
  - [x] Wire indexing into `PostgresStore` & `MemoryStore` on `PATCH /api/v1/makers/me`, `POST /api/v1/makers/me/works`, and new `POST/PATCH /api/v1/makers/me/offerings` (`source_hash` check invalidates stale tags automatically).
  - [x] Backfill indexed tags during `migrate.py --seed`.
  - **Deliverable & Gate:** Unit tests prove editing a work invalidates old tags, new tags appear immediately in search, hallucinated quotes are rejected, and query-time discovery reads indexed tags rather than full raw portfolio text.

- [x] **Step 3 — Upgrade Agent 2: Multi-Pathway Decomposition & History Alignment (`project/discovery/`)**
  - [x] Upgrade brief decomposition to emit alternative **pathways** (`OR` material/process options like *Acrylic* vs. *Steel* vs. *Metal + Acrylic* for *"shiny custom award"*, plus partial 1-skill / 2-skill / full coverage groups) alongside `AND` multi-craft commissions.
  - [x] Replace raw catalogue stuffing with indexed tag lookup from `portfolio_skill_tags` + dynamic exposure counts from Neon `runs`.
  - [x] Implement the **Portfolio-History Alignment** scoring breakdown (`score_breakdown`) differentiating cloned-skill workers by historical `Project` domain alignment.
  - [x] Implement real `feedback`-reactive revision rules (`SHORTFALL`, `DEADLINE_EXCEEDED`, `OVER_BUDGET`).
  - **Deliverable & Gate:** Cloned-worker test passes (worker with aligned award history outranks generic metalworker); *"custom made shiny award"* returns selectable 1-, 2-, and 3-skill pathways; `"no resin"` exclusions hold.

- [x] **Step 4 — Upgrade Agent 3: Rate & `est` Capacity Solver (`project/feasibility/`)**
  - [x] Support `capacity_mode == "rate"` (`effective_capacity = units_per_day * deadline_days`, e.g., `100/day * 10d = 1,000`) and `capacity_mode == "custom_est"` (`lead_days_min`–`lead_days_max` ranges, setting `is_estimated=True` and reporting explicit uncertainty).
  - [x] Evaluate every candidate `PathwaySpec` independently so the buyer receives **multiple valid options** (e.g., *Path A: Single Acrylic Workshop — 5d est*, *Path B: Metal + Acrylic Combo — 10–14d est*) plus clear rejection reasons for infeasible options.
  - [x] Emit structured `RejectionReason` objects for Agent 2's bounded revision pass.
  - **Deliverable & Gate:** Unit tests verify `100/day × 10 days = 1,000` capacity, `est` range propagation, multi-pathway evaluation, and non-fabricated `None` unknowns.

- [x] **Step 5 — Wire LangGraph `StateGraph` Orchestrator (`project/api/graph_runner.py` & `agent_runner.py`)**
  - [x] Define `MakeWiseGraphState` (`TypedDict` / Pydantic) and build a compiled `langgraph.graph.StateGraph` with nodes: `decompose_and_retrieve` → `assess_pathways` → *(conditional edge `should_revise`)* → `revise_shortlist` → `recheck_splits` → `finalize_trace`.
  - [x] Persist typed `agent_messages`, pathway options, and live exposure metrics in Neon `runs`, and remove redundant `_fallback_*` code and string-parsing hacks (`"excluded ("`).
  - **Deliverable & Gate:** LangGraph execution trace persists cleanly in Neon and passes all API, ownership, and concurrency checks.

- [x] **Step 6 — Web UI & Maker Offering Editor (`project/web/src/`)**
  - [x] **Maker `#worker/profile` & `#worker/showcase`:** Allow makers to manage `maker_offerings` (`capacity_mode`: daily rate vs. fixed vs. custom `est` range, `units_per_day`, `lead_days_min`–`lead_days_max`, `unit_price_lkr`) and view extracted `portfolio_skill_tags` badges on each work.
  - [x] **Buyer `#browse`:** Render **selectable pathway cards** (e.g., *1-Skill Acrylic*, *2-Skill Metal+Wood*, *All 3 Skills*) showing `score_breakdown` ("Why ranked #1: 3 matching past award projects"), `(est)` lead-time badges, and one-click **"Select pathway & contact workshops"** keeping the brief intact.
  - [x] **Outcomes `#outcomes`:** Display conversion funnel (`requests -> enquiries -> replies`), Gini exposure balance metric, and estimated vs. confirmed breakdown; clean up dead `SkillResults.tsx` / `market.ts`.
  - **Deliverable & Gate:** `tsc --noEmit && vite build` passes; end-to-end two-account browser test verifies worker offering creation → indexed discovery → pathway selection → enquiry → reply.

- [x] **Step 7 — Honest 4-Way Empirical Evaluation (`project/evaluation/`)**
  - [x] Expand `frozen_inputs.json` to **30 cases**, adding: *"custom shiny award"* (multi-pathway), cloned-skill portfolio-history tiebreaker, `100/day × 10d` batch rate, `"painted on wood"` substrate trap, and `"no resin"` exclusion.
  - [x] Add a genuine **`ner_tfidf_cosine`** baseline and a **real single-prompt Gemini (`gemini-flash-lite-latest`)** runner (with recorded replay JSON for deterministic CI).
  - [x] Report side-by-side metrics across all 4 approaches (`rule_baseline`, `ner_tfidf_cosine`, `single_prompt_gemini`, `langgraph_3_agent`): **False-Feasible Safety Rate**, **Qualified Top-3 Match Rate**, **Feasible Fulfilment Rate**, **Citation Precision**, **Exposure Gini Index**, **Revision Recovery Rate**, **Token Usage**, and **Latency**.

### Post-Step 7 Hardening Fixes (Audit Findings)

- [x] **Step 8 — Enforce Full Sequential Handoff Timing on Multi-Craft Collaborations (`project/feasibility/assess_agent.py`)**
  - [x] Track `sequential_days = sum(lead_days_list)` (and `(est_min_sum, est_max_sum)` when `is_estimated=True`) across ordered collaboration stages instead of only logging `timing_note`.
  - [x] Enforce `if brief.deadline_days is not None`: return `infeasible` with `RejectionReason(code="DEADLINE_EXCEEDED")` whenever `est_min_sum > brief.deadline_days` (or exact `sequential_days > brief.deadline_days`), and `needs_confirmation` when `est_min_sum <= brief.deadline_days < est_max_sum` (6d panel + 6d painting = 12d > 10d deadline must fail, never pass as `feasible`).
  - [x] Support explicit `parallel_stages: bool = False` on `Brief` / collaboration planner only if stages genuinely execute independently without sequential dependency.
  - **Deliverable & Gate:** Unit test passes proving `6d build + 6d paint = 12d` against `deadline_days=10` returns `infeasible` (`DEADLINE_EXCEEDED`) while `deadline_days=14` stays `feasible`.

- [x] **Step 9 — Exhaust Single-Workshop Full-Order Check Before Splitting or Rejecting (`project/feasibility/assess_agent.py`)**
  - [x] Search **all** eligible same-skill workshops in `eligible` for one that can fulfil `qty` alone within `deadline_days` and `budget_lkr` (preferring lowest total cost among capable single workshops) rather than checking only `eligible[0]` (lowest unit price).
  - [x] Ensure `divisible=False` and `divisible=True` both prefer a capable higher-unit-price workshop (`eligible[1]` with capacity ≥ `qty` within budget) over unnecessarily splitting or falsely returning `SHORTFALL` / `infeasible`.
  - **Deliverable & Gate:** Unit test passes where cheap Maker A has capacity `50` (`600 LKR`) and Maker B has capacity `100` (`650 LKR`) on `qty=100`: returns `feasible` (`single`, Maker B, `65,000 LKR`) under both `divisible=False` and `divisible=True`.

- [x] **Step 10 — Semantic Skill-Action Entailment Guard Beyond Literal Substring Quotes (`project/discovery/indexer.py`, `model_adapter.py`)**
  - [x] Add `verify_skill_entailment(skill, quote)` in [indexer.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/indexer.py) and `validate_interpretation()` in [model_adapter.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/model_adapter.py) to reject real literal quotes whose verb/action governs painting/finishing a substrate rather than fabricating it (e.g., reject claiming `"Woodworking"` from `"Painted a wooden cabinet"` or `"Painted menu board on a wooden board"` even when quoted verbatim in `gemini` mode).
  - [x] Maintain process-verb allowlists & cross-craft passive-substrate veto rules per canonical craft so Gemini hallucinations of the wrong craft using real substrings are stripped deterministically.
  - **Deliverable & Gate:** Adversarial `gemini`-mode tests confirm `"Painted a wooden cabinet"` literally quoted for `"Woodworking"` is rejected, while keeping `"Painting"` supported by that same quote.

- [x] **Step 11 — Booked Capacity & Open-Slot Availability Accounting (`005_offering_availability.sql`, `models.py`, `assess_agent.py`, Web UI)**
  - [x] Add `booked_days` / `booked_units` (and `capacity_confirmed: bool`) to `maker_offerings` (`005_offering_availability.sql`), `OfferingSpec`, `OfferingCreate`/`Update`, and `#worker/profile` UI so workshops declare how many days or units are already committed.
  - [x] Update `_resolve_capability()` so `open_days = max(0, deadline_days - booked_days)` and `effective_capacity = max(0, daily_rate * open_days - booked_units)` (so `100/day` booked `8/10` days yields `200`, not `1,000`); if booking load is unconfirmed on a pure rate offering without an explicit open cap, flag `is_estimated=True` and gap requiring slot confirmation instead of guaranteeing `100%` open capacity.
  - **Deliverable & Gate:** Tests verify `100/day` booked 8 of 10 days resolves to `200` open units (triggering split/shortfall for `500`), and Maker `#worker/profile` lets workshops set booked days/units.

- [x] **Step 12 — Firm Buyer Constraint Guard & Mandatory Approval on Material/Spec Substitutions (`models.py`, `pathways.py`, `assess_agent.py`, `graph_runner.py`, Web UI)**
  - [x] Add `strict_material: bool = True` (defaulting `True` when `brief.material` or an explicit material like `"brass"` is requested in `brief.idea`), plus `substitutions: list[str]` and `requires_buyer_approval: bool = False` on `Assessment` / `PathwaySpec`.
  - [x] Enforce inside Agent 3 & LangGraph: if a revised or fallback pathway switches away from a firm buyer requirement (e.g., *brass → acrylic* to satisfy `DEADLINE_EXCEEDED` or `OVER_BUDGET`), **block `status="feasible"`**, force `status="needs_confirmation"`, set `requires_buyer_approval=True`, and emit an explicit substitution warning requiring buyer confirmation in `#browse`.
  - **Deliverable & Gate:** Unit & graph tests verify revising a firm `"brass"` brief under tight deadline/budget never returns silent `feasible` on `"acrylic"`, instead surfacing `needs_confirmation` + `requires_buyer_approval=True`.

- [x] **Step 13 — Controlled Multi-Agent Ablation Study Demonstrating Marginal Component Value (`project/evaluation/runner.py`, `scenarios.py`, `test_step13_ablation.py`)**
  - [x] Add **4 controlled ablation modes** over the expanded frozen suite (including new revision-recovery scenarios where Pass-1 greedy shortlist hits `SHORTFALL` / `OVER_BUDGET` / `DEADLINE_EXCEEDED` and Pass-2 teamwork recovers):
    1. `ablation_no_agent1_alignment` (same LangGraph graph & math solver, with indexed history alignment disabled)
    2. `ablation_no_agent3_solver` (Agent 2 ranking/proposal only, naive top-1 capacity/timing acceptance)
    3. `ablation_no_revision_loop` (Agent 2 + Agent 3 with `max_retries=0`, no Pass-2 teamwork recovery)
    4. `langgraph_3_agent_full` (complete system)
  - [x] Report side-by-side marginal deltas (`Δ Status Acc`, `Δ Cloned-Tiebreaker Rank`, `Δ Safety Rate`, `Δ Rev Recovery Rate`) proving independently what **Agent 1**, **Agent 3**, and **the Agent 2 ↔ Agent 3 retry loop** each contribute.
  - **Deliverable & Gate:** Evaluation suite prints a clean ablation table where `Rev Recovery Rate > 0` on Pass-2 recoverable cases and each removed component produces a measurable, non-zero drop on its targeted metric class.

### Post-Step 13 Product & UX Enhancements (Scheduling Calendar & Modal-Driven Workflow)

- [ ] **Step 14 — Project Acceptances, Date-Range Bookings & Availability Calendar (`006_project_bookings.sql`, `models.py`, `store.py`, `routes.py`, `assess_agent.py`, Web UI)**
  - [ ] Add `project_bookings` (`booking_id`, `maker_id`, `offering_id`, `request_id`, `enquiry_id`, `buyer_uid`, `start_date`, `end_date`, `reserved_units`, `status IN ('accepted', 'in_progress', 'completed', 'cancelled', 'blocked')`, `notes`) in [006_project_bookings.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/006_project_bookings.sql), plus corresponding Pydantic contracts (`BookingSpec`, `BookingCreate`) and `MemoryStore` / `PostgresStore` CRUD.
  - [ ] Add acceptance/booking endpoints (`POST /api/v1/enquiries/{enquiry_id}/accept` for buyers confirming a replied quote into booked calendar dates, and `GET/POST/PATCH /api/v1/makers/me/bookings` + `GET /api/v1/makers/{maker_id}/calendar` so makers can also mark blocked dates manually).
  - [ ] Update `_resolve_capability()` to subtract active overlapping `project_bookings` (counting overlapping calendar days within `[today, today + deadline_days]` and `reserved_units`) alongside manual offering buffers so accepted orders dynamically reduce workshop open capacity.
  - [ ] Build a visual **Availability Calendar** component in [project/web/src/BookingCalendar.tsx](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/BookingCalendar.tsx): monthly calendar grid highlighting booked project date spans, manual blocked dates, and open days—embedded in `#worker/calendar` (with click-to-block dates & hover/click booking details) and shown read-only on `#maker/{id}` so buyers see real workshop availability.
  - **Deliverable & Gate:** API + solver tests verify accepting a quote creates a `project_bookings` entry and reduces `effective_capacity` for overlapping target windows; `#worker/calendar` and `#maker/{id}` render booked vs. open dates accurately and `vite build` passes cleanly.

- [ ] **Step 15 — Modal-Driven Workflow & Clean Progressive-Disclosure UI/UX ([project/web/src/](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/))**
  - [ ] Create reusable accessible UI primitives (`Modal` dialog + `SlideDrawer` + `StepIndicator` with `Esc` dismiss, backdrop click, keyboard focus restoration, and clean spacing/tokens in [style.css](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/style.css)) so pages show clear primary actions instead of dumping all forms, inputs, and agent logs inline at once.
  - [ ] Refactor the **Buyer workflow** (`Buyer`, `RequestAssessmentPanel`, and maker detail view in [MarketViews.tsx](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/MarketViews.tsx)):
    - Keep `#browse` focused on a clean, single-row brief composer + scannable candidate/pathway cards, moving secondary constraints (`quantity`, `material`, `strict_material`, `divisible`, `parallel_stages`, `budget`, `deadline` refinement), `"Why / Trace"` inspection, and `"Buyer approval — substitution review"` into focused modals/drawers triggered only when needed.
    - Replace the inline bottom-of-page enquiry form on `#maker/{id}` with clean `"Request Quote"` / `"Ask Question"` buttons opening an **Enquiry Composer Modal**, plus an **"Accept Quote & Schedule Dates"** modal on `#sent` replied quotations.
  - [ ] Refactor the **Maker workflow** (`Worker` in [MarketViews.tsx](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/web/src/MarketViews.tsx)):
    - Separate `#worker/profile`, `#worker/showcase`, `#worker/calendar`, and `#worker/inbox` cleanly around scannable summary cards: move *"Edit Studio Profile"*, *"Add / Edit Service Offering"*, *"Add / Edit Portfolio Work"*, *"Block Calendar Dates"*, and *"Reply to Client Enquiry"* into dedicated **Modals** instead of rendering stacked open forms inline.
  - **Deliverable & Gate:** `tsc --noEmit && vite build` succeeds cleanly and headless browser verification confirms all Buyer and Maker journeys (plan creation, constraint refinement modal, pathway selection, quote enquiry modal, maker offering/profile/showcase modals, inbox reply modal, quote acceptance booking, and calendar rendering) work smoothly with zero layout clutter or console errors.

---

## 6. How This Makes the Multi-Agent Architecture Foolproof for Review

| Judge / Reviewer Objection | How the Improved System Answers It |
| --- | --- |
| *"Why not just NER + cosine similarity?"* | Stage-0 tag/keyword lookup handles fast pre-filtering, while the **4-way evaluation** proves NER/cosine fails on `"painted on wood"` false positives, `"no resin"` negations, `"shiny award"` pathway decomposition, and capacity/split math. |
| *"Isn't putting full portfolios in prompts expensive?"* | **Agent 1 (Write-Time Indexer)** extracts verified `portfolio_skill_tags` on publish/edit with `source_hash` invalidation + **skill-action entailment checks**, keeping query-time discovery `O(top-K)` without wrong-craft substring matches. |
| *"Why doesn't one LLM prompt do everything?"* | **Single-prompt Gemini** in the benchmark proves how often 1-shot LLMs invent missing prices (`0.571` safety) or consume `110×` more tokens; separating **Agent 2 (Semantic Proposal + History Ranking)** from **Agent 3 (Deterministic Sequential Timing, Booked-Slot Rate/`est` & Strict-Constraint Solver)** enforces real production feasibility. |
| *"Is the revision loop actually doing anything, or which change helped?"* | **Step 13's controlled ablation benchmark** isolates Agent 1 indexing, Agent 3 deterministic validation, and the LangGraph bounded retry loop individually—measuring exact `Revision Recovery Rate` deltas without confounding changes. |
