# Improvement Plan — Step 3 Progress Log

## Scope Completed
- Added [pathways.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/pathways.py):
  - `extract_exclusions()` & `is_term_excluded()` enforcing explicit negations (`no resin`, `no epoxy`, `no acrylic`, etc.).
  - `decompose_pathways()` emitting selectable 1-, 2-, and 3-skill `OR` + `AND` fabrication routes (`p-acrylic-1skill`, `p-metal-1skill`, `p-wood-1skill`, `p-metal-acrylic-2skill`, `p-metal-wood-2skill`, `p-resin-metal-2skill`, `p-full-3skill`) alongside standard `AND` pathways.
  - `extract_query_profile()` & `compute_history_alignment()` weighting historical `Project` evidence (`1.5x`) vs. `Product` (`1.0x`) and bio-only claims (`0.5x`) across indexed `portfolio_skill_tags`.
- Added `"Acrylic fabrication"` rules in [skills.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/skills.py) and extended `DiscoveryResult` / `RequestRunResult` in [models.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/models.py) and [schemas.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/schemas.py) (`exclusions`, `uncovered_tasks`, `pathways`, `decomposed_skills`), keeping Phase 4 snapshot digest invariant in [frozen_snapshot.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/frozen_snapshot.py).
- Upgraded [discover_agent.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/discover_agent.py):
  - Replaced `workmanship` scoring with `(0.35 * skill_match + 0.40 * history_alignment + 0.25 * evidence_depth)` and populated full `score_breakdown`, `history_alignment_score`, and `matched_project_count`.
  - Added broad family matching (`metal` -> `steel`/`brass`, `wood` -> `oak`/`mahogany`) without cross-conflicting concrete sub-materials.
  - Implemented strategy-changing `feedback` revisions (`SHORTFALL` overflow capacity sort, `DEADLINE_EXCEEDED` lead-time sort, `OVER_BUDGET` cost & lower-tier sort).
- Added live `get_exposure_counts()` across `MemoryStore` & `PostgresStore` in [store.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/store.py) and wired exposure counts + `work_kinds` through [routes.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/routes.py) and [agent_runner.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/agent_runner.py).
- Added 4 Step 3 unit tests in [test_step3_pathways_and_alignment.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/test_step3_pathways_and_alignment.py).

## Verification Results
- `.\.venv\Scripts\python.exe -m pytest -v`: **67 passed** (0 failed).
- `npm.cmd --prefix project/web run build`: exited `0` (`tsc --noEmit && vite build`, built in `1.46s`).
