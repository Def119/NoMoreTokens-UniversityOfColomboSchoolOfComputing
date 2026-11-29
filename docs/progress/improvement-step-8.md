# Progress Log — Step 8: Sequential Collaboration Handoff Enforcement

## Summary of Changes
- **`project/contracts/models.py`**: Added `parallel_stages: bool = False` to `Brief`.
- **`project/evaluation/frozen_snapshot.py`**: Added `"parallel_stages": False` to `_STEP1_OPTIONAL_FIELDS` for canonical digest stability.
- **`project/feasibility/assess_agent.py`**:
  - Updated `_resolve_capability()` so rate-based offerings scale `lead_days`, `lead_days_min`, and `lead_days_max` using `actual_days = max(lead_min, ceil(qty / daily_rate))` instead of a full-batch ceiling window.
  - Updated `_assess_collaboration()` to track `sequential_days = sum(lead_days_list)` and `(est_min_sum, est_max_sum)` across ordered stages.
  - Enforced `DEADLINE_EXCEEDED` (`infeasible`) when `sequential_days` / `est_min_sum > brief.deadline_days` (unless `brief.parallel_stages=True`), and `needs_confirmation` when `est_min_sum <= brief.deadline_days < est_max_sum` with `is_estimated=True`.
- **Scenario & Test Alignment**: Updated `collab-cafe-wall-feasible` (`17d` sequential -> `deadline_days=18`), `collab-3-craft-sculpture-feasible` (`34d` sequential -> `deadline_days=35`), `test_phase3_collab_and_revisions.py`, `test_phase4_merged_build.py`, and re-exported `project/evaluation/frozen_inputs.json` (`sha256=3431da6dd33d`).
- **New Tests**: Added `project/feasibility/test_step8_sequential_collab_timing.py`.

## Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **83 passed** (0 failures)
- `npm.cmd --prefix project/web run build` -> Vite + `tsc --noEmit` built cleanly in `1.03s`
