# Role C Progress Log — Phase 2–7 Deterministic Feasibility & Comparison Runner

**Date:** 2026-11-29  
**Owner:** Developer C (Production Feasibility & Evaluation)  
**Branch:** `phase-1/foundation`

## Summary of Phase 2–7 Work

### 1. Deterministic Feasibility Engine ([project/feasibility/assess_agent.py](../../project/feasibility/assess_agent.py) & `__init__.py`)
- Implemented `assess(brief: Brief, candidates: list[Candidate], catalogue: list[Maker]) -> Assessment` matching the `Assess` protocol in [project/contracts/models.py](../../project/contracts/models.py) and exported via `project/feasibility/__init__.py` (automatically wired into Role A's [agent_runner.py](../../project/api/agent_runner.py)).
- Enforces:
  - **Material & unit compatibility:** Rejects incompatible materials as `infeasible`; flags mismatched capacity units in `gaps`.
  - **Missing capacity / price / lead time:** Returns `needs_confirmation` with `indicative_total_lkr=None` and explicit `gaps` (never fabricating quotes or commitments).
  - **Deadline & budget checks:** Rejects lead times exceeding `brief.deadline_days` and totals exceeding `brief.budget_lkr` as `infeasible`.
  - **Single & 2-workshop split allocations:** Allocates cheapest eligible single maker if `available_units >= qty`; when `divisible=True`, selects the cheapest compatible same-skill pair `(first, second)` summing to `qty` within budget.
  - **Multi-craft collaboration:** Picks one best workshop per task/skill (`_assess_collaboration`), checks combined lead times and budget, and keeps underspecified commissions as `needs_confirmation`.

### 2. Feasibility Unit Tests ([project/feasibility/test_assess.py](../../project/feasibility/test_assess.py))
- Added 12 tests covering all 8 Phase 1 spec cases plus missing-price-only, missing-capacity-only, 3-workshop `(m1, m3)` split selection, and over-budget split rejection.

### 3. Evaluation Comparison Runner ([project/evaluation/runner.py](../../project/evaluation/runner.py) & [test_runner.py](../../project/evaluation/test_runner.py))
- Built `run_comparison(cases, model_mode)` comparing `rule_baseline`, `single_agent`, and `two_agent` on identical inputs and reporting `qualified_match_rate`, `feasible_fulfilment_rate`, `avg_indicative_cost_lkr`, `fair_exposure_unique_makers`, `contradictions_caught`, `revisions_triggered`, `needs_confirmation_count`, and `latency_ms`.

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **49 passed** (`15` Role C feasibility/evaluation tests + `20` Role B discovery tests + `14` Role A API/acceptance/Neon tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` passed (`1.14s`).
