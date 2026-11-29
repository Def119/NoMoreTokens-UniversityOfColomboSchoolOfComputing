# Role C Progress Log — Phase 0–2 Contract Review & Expected Outcomes Spec

**Date:** 2026-11-29  
**Owner:** Developer C (Production Feasibility & Evaluation)  
**Branch:** `phase-1/foundation`

## Summary of Phase 0–2 Work

### 1. Contract & Fixture Review
- Reviewed `Brief`, `Maker`, `Candidate`, `Assignment`, `Assessment`, `SamplePlan`, and the `Assess` protocol in [project/contracts/models.py](../../project/contracts/models.py) alongside [project/contracts/example.json](../../project/contracts/example.json).
- Verified the synthetic split math (`120 × 650 + 80 × 700 = LKR 134,000 <= LKR 140,000`, `max(12, 14) = 14 <= 14` days) and confirmed missing measurements stay `None` (`null`).

### 2. Expected Outcome Specifications ([project/feasibility/spec.py](../../project/feasibility/spec.py))
- Defined `FeasibilityCase`, `ExpectedAssignment`, and `build_phase1_spec_cases()` covering 8 benchmark scenarios:
  - `split-200-bags-example`: `120 + 80` cotton bag split (`feasible`, `split`, `LKR 134,000`).
  - `single-100-bags`: `100` cotton bags at `maker-x` (`feasible`, `single`, `LKR 65,000`).
  - `collab-cafe-wall-pending`: Underspecified café wall (`needs_confirmation`, `collaboration`, required `gaps`).
  - `collab-cafe-wall-feasible`: Refined café wall with `LKR 35,000` budget and `14`-day deadline (`feasible`, `collaboration`, `LKR 29,000`).
  - `infeasible-deadline-2-days`: Impossible 2-day deadline (`infeasible`, `None` total).
  - `infeasible-incompatible-material`: Leather brief against cotton-only workshops (`infeasible`, `None` total).
  - `infeasible-indivisible-200`: `divisible=False` for `200` bags (`infeasible`, `None` total).
  - `unknown-missing-capacity-and-price`: Missing capacity, lead time, and price (`needs_confirmation`, `None` total, required `gaps`).

### 3. Tests ([project/evaluation/test_phase1_spec.py](../../project/evaluation/test_phase1_spec.py))
- Added 2 tests verifying `example.json` arithmetic/lead-time invariants and validating all 8 Phase 0–2 feasibility cases.

## Verification Run
- `.\.venv\Scripts\python.exe -m pytest -v`: **36 passed** (including Role C's 2 spec tests, Role B's 20 discovery tests, and Role A's 14 API/acceptance/Neon tests).
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` passed (`1.08s`).
