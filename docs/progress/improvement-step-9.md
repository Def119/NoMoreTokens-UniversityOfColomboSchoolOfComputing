# Progress Log — Step 9: Full Eligible Single-Workshop Check Before Splitting

## Summary of Changes
- **`project/feasibility/assess_agent.py`**:
  - Updated `_assess_single_pool()` to evaluate **all** `capable_singles` (`available_units >= qty`) and `within_budget_singles` sorted by lowest total cost (`unit_price_lkr`)—preferring confirmed-feasible singles over estimated deadline overruns—rather than stopping if `eligible[0]` lacks capacity.
  - Preserved divisible split fallback when no single workshop fits within `budget_lkr` (or has enough capacity), accurately returned `OVER_BUDGET` instead of `SHORTFALL` when a capable single exists over budget, and calculated `SHORTFALL` against the largest eligible workshop capacity.
- **New Tests**: Added `project/feasibility/test_step9_single_workshop_exhaustion.py`.

## Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **83 passed** (0 failures)
- `npm.cmd --prefix project/web run build` -> Vite + `tsc --noEmit` built cleanly in `1.03s`
