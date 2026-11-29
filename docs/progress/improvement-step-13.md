# Progress Log — Step 13: Controlled Multi-Agent Ablation Study

## Summary of Changes
- **Ablation Controls (`project/discovery/discover_agent.py`, `project/api/graph_runner.py`)**:
  - Added `per_skill_limit` and `use_indexed_alignment` to `discover()`, plus `max_retries`, `pass1_per_skill_limit`, and `use_indexed_alignment` on `run_makewise_graph()` so each component can be cleanly toggled without changing shared scoring or graph topology.
- **Expanded Ablation Benchmark Suite (`project/evaluation/scenarios.py`)**:
  - Kept the 30-case `build_evaluation_suite()` intact for Step 7 / frozen digest guarantees, and added `build_ablation_suite()` (34 cases) adding Pass-2 revision-recovery scenarios (`ablation-recovery-over-budget-boutique`, `ablation-recovery-shortfall-overflow`, `ablation-recovery-booked-slot-shortfall`) and `cloned-history-award-lexicographic-tie`.
- **Ablation Runner & Markdown Report (`project/evaluation/runner.py`, `project/evaluation/test_step13_ablation.py`)**:
  - Added `AblationMetrics`, `AblationReport`, `_naive_top1_assess_for_ablation()`, `run_ablation_study()`, and `format_ablation_report()` reporting all 4 ablation modes and marginal deltas (`Δ Status Acc`, `Δ Cloned-Tiebreaker Rank`, `Δ Safety Rate`, `Δ Rev Recovery Rate`).

## Observed Ablation Results (`python -m project.evaluation.runner`)
| Ablation Mode | Status Acc | Δ Status Acc | Cloned Top-1 | Δ Cloned-Tiebreaker Rank | Safety Rate | Δ Safety Rate | Rev Recovery | Δ Rev Recovery Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ablation_no_agent1_alignment` | 34/34 (1.000) | +0.000 | 0.500 | -0.500 | 1.000 | +0.000 | 6/12 (0.500) | -0.038 |
| `ablation_no_agent3_solver` | 21/34 (0.618) | -0.382 | 1.000 | +0.000 | 0.786 | -0.214 | 0/0 (0.000) | -0.538 |
| `ablation_no_revision_loop` | 27/34 (0.794) | -0.206 | 1.000 | +0.000 | 1.000 | +0.000 | 0/0 (0.000) | -0.538 |
| `langgraph_3_agent_full` | 34/34 (1.000) | +0.000 | 1.000 | +0.000 | 1.000 | +0.000 | 7/13 (0.538) | +0.000 |

## Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **93 passed** (0 failures)
- `npm.cmd --prefix project/web run build` -> `tsc --noEmit && vite build` built cleanly in `1.06s`
