# Role B Progress Log — Phase 2–7 Discovery, Mandatory Filters, Scoring & Tests

**Date:** 2026-11-29  
**Owner:** Developer B (Discovery, Catalogue Seed, Evidence, Provider Adapter)  
**Branch:** `phase-1/foundation`

## Summary of Phase 2–7 Work

### 1. Discovery Implementation ([project/discovery/discover_agent.py](../../project/discovery/discover_agent.py) & `__init__.py`)
- Implemented `discover(brief: Brief, catalogue: list[Maker], feedback: str | None = None) -> DiscoveryResult` matching the `Discover` protocol in [project/contracts/models.py](../../project/contracts/models.py), exported via `project/discovery/__init__.py`.
- Automatically connected to Role A's orchestrator ([project/api/agent_runner.py](../../project/api/agent_runner.py)), with a constraint-rejection guard so mandatory deadline/material exclusions return `infeasible` cleanly in `RequestRunResult`.

### 2. Mandatory Filters (Pre-Ranking)
- **Skill / process compatibility:** Decomposes `brief.idea` (+ `material`, `unit`) via `skills.interpret` and matches across `interpret` tags, `index_tags(PILOT_CATALOGUE)`, and contract `Maker.skill`/`sample`.
- **Material compatibility:** Excludes makers whose known `material` conflicts with `brief.material`.
- **Unit compatibility:** Excludes makers whose known `unit` differs from `brief.unit`.
- **Known deadline constraint:** Excludes makers whose `lead_days > brief.deadline_days`.

### 3. Proposal-Weighted Ranking & Evidence Lookup
- Scores eligible makers using the proposal weights from [PROJECT_DETAILS.md](../PROJECT_DETAILS.md):
  - Workmanship & fit (`30%`), Affordability (`20%`), Reputation & reliability (`15%`, keeping missing reviews neutral at `0.5`), Capacity & lead time (`20%`), Local accessibility (`10%`), and Opportunity balance (`5%`, bounded boost for lower-exposure eligible makers that never overrides mandatory requirements).
- Cites grounded `evidence_ids` per candidate, records `feedback` revision context when provided, and surfaces `None` capacity, price, lead time, material, and review counts in `Candidate.missing`.
- Returns targeted clarification questions and `candidates=[]` for vague briefs, and prompts for dimensions/budget/timeline on underspecified multi-craft briefs.

### 4. Unit Tests ([project/discovery/test_discover.py](../../project/discovery/test_discover.py))
- Added 6 tests covering vague briefs, café wall commissions, mandatory material/unit/deadline filtering, `example.json` + shortfall `feedback` revision, explicit `Candidate.missing` unknowns, and neutral-unknown reputation + opportunity balance.
- Updated `test_outcomes_summary_and_provider_failure_resilience` in [project/api/test_api.py](../../project/api/test_api.py) to also monkeypatch `project.discovery.discover_agent.interpret` now that live `project.discovery.discover` is wired.

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **27 passed** (`13` discovery tests across `test_catalogue.py`, `test_discover.py`, `test_skills.py` + `14` Role A API/acceptance/Neon tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` passed (`998ms`).
