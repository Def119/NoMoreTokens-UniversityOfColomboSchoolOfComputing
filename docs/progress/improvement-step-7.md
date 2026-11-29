# Improvement Plan — Step 7 Progress Log

## Scope Completed
- Expanded frozen benchmark suite to **30 cases** (`sha256=9e6ed0eadd78`) across [spec.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/feasibility/spec.py), [scenarios.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/scenarios.py), [frozen_snapshot.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/frozen_snapshot.py), and [frozen_inputs.json](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/frozen_inputs.json), adding `shiny-award-multi-pathway`, `cloned-history-award-tiebreaker`, `rate-100-per-day-10d-batch`, `substrate-trap-painted-wood-shelf`, `exclusion-no-resin-sculpture`, and `rate-split-recovery-60-plus-50`.
- Added pure-Python `run_ner_tfidf_cosine()` baseline in [baseline.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/baseline.py).
- Built live + recorded single-prompt evaluator (`gemini-flash-lite-latest`) in [single_prompt_gemini.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/single_prompt_gemini.py) and recorded 30 real responses + actual `totalTokenCount` values into [gemini_single_replay.json](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/gemini_single_replay.json).
- Upgraded [runner.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/runner.py) with `run_four_way_evaluation()` and `format_markdown_report()` reporting all 8 benchmark metrics.
- Fixed broad material family matching (`metal` <-> `steel`/`brass`, `wood` <-> `oak`/`timber`) in [pathways.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/pathways.py) and single-route `AND` uncovered-task enforcement in [graph_runner.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/graph_runner.py).
- Added [test_step7_four_way_evaluation.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/test_step7_four_way_evaluation.py) and aligned case-count checks in [test_phase3_collab_and_revisions.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/feasibility/test_phase3_collab_and_revisions.py) and [test_phase4_merged_build.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/test_phase4_merged_build.py).

## 4-Way Benchmark Output (`python -m project.evaluation.runner`)
| Approach | Status Acc | False-Feasible Safety | Top-3 Match | Feasible Fulfilment | Citation Prec | Exposure Gini | Rev Recovery | Tokens | Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rule_baseline` | 17/30 | 0.571 | 0.567 | 0.562 | 1.000 | 0.538 | 0.000 | 0 | 0.9 |
| `ner_tfidf_cosine` | 19/30 | 0.714 | 0.933 | 0.562 | 1.000 | 0.399 | 0.000 | 0 | 3.5 |
| `single_prompt_gemini` | 23/30 | 0.571 | 0.867 | 0.938 | 1.000 | 0.494 | 0.000 | 30114 | 0.7 |
| `langgraph_3_agent` | 30/30 | 1.000 | 0.833 | 1.000 | 1.000 | 0.398 | 0.000 | 273 | 86.5 |

## Full Verification Results
- `.\.venv\Scripts\python.exe -m project.db.migrate --seed --smoke`: `Smoke OK: makers=14, portfolio_items=17, maker_offerings=14, portfolio_skill_tags=17, accounts=2`
- `.\.venv\Scripts\python.exe -m pytest -v`: **78 passed** (`0 failed`)
- `npm.cmd --prefix project/web run build`: `tsc --noEmit && vite build` exited `0` (`built in 1.20s`)
