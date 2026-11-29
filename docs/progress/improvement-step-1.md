# Improvement Plan — Step 1 Progress Log

## Scope Completed
- Added `langgraph>=0.3,<1` (`0.6.11`) and `langchain-core>=0.3,<1` (`0.3.86`) to [requirements.txt](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/requirements.txt) and installed into `.venv`.
- Added idempotent migration [003_offerings_and_indexing.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/003_offerings_and_indexing.sql):
  - `maker_offerings` (`offering_kind IN ('rate', 'custom_est')`, `daily_rate`, `lead_days_min`, `lead_days_max`, `est_note`)
  - `portfolio_skill_tags` with GIN indexes on `skills`, `materials`, `keywords`
  - `runs.agent_messages` JSONB column
- Added `schema_migrations` tracking to [migrate.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/migrate.py) so re-running `--seed --smoke` is safe against existing databases and reports `maker_offerings` and `portfolio_skill_tags` counts.
- Synced all 14 pilot workshops, 17 portfolio works (including updated `maker-x:batch` wording), and 14 initial `rate`/`custom_est` offerings across [seed_catalogue.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/seed_catalogue.sql) and `MemoryStore` in [store.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/store.py).
- Added backward-compatible contract extensions (`OfferingSpec`, `IndexedTag`, `PathwaySpec`, `RejectionReason`, plus optional defaults on `Candidate`, `DiscoveryResult`, and `Assessment`) in [models.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/models.py) and preserved Phase 4 snapshot hashing in [frozen_snapshot.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/evaluation/frozen_snapshot.py).
- Updated 14-profile assertions in [test_api.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/test_api.py) and [test_acceptance_journeys.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/test_acceptance_journeys.py), and added [test_step1_contracts_and_seed.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/test_step1_contracts_and_seed.py).

## Verification Results
- `.\.venv\Scripts\python.exe -m project.db.migrate --seed --smoke`: exited `0` (`makers=14, portfolio_items=17, maker_offerings=14, portfolio_skill_tags=0, accounts=2`).
- `.\.venv\Scripts\python.exe -m pytest -v`: **58 passed** (0 failed).
- `npm.cmd --prefix project/web run build`: exited `0` (Vite production bundle built in `1.07s`).
