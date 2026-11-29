# Improvement Plan — Step 2 Progress Log

## Scope Completed
- Added additive migration [004_indexer_source_hash.sql](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/004_indexer_source_hash.sql) adding `source_hash` and `evidence_quotes` columns to `portfolio_skill_tags`, and extended `IndexedTag` in [models.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/contracts/models.py).
- Built **Agent 1 (Write-Time Catalogue Indexer)** in [indexer.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/indexer.py):
  - `extract_and_verify_tags(maker_text, work)` supports both offline `fixture` extraction and `gemini` (`gemini-flash-lite-latest`), verifying every `evidence_quote` is an exact literal substring of the source blob and rejecting ungrounded/hallucinated claims.
  - `reindex_work_if_stale(...)` short-circuits via SHA-256 `source_hash` when unchanged and refreshes stale tags when edited.
- Wired write-time indexing and offering/work CRUD across [schemas.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/schemas.py), [store.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/store.py) (`MemoryStore` & `PostgresStore`), and [routes.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/routes.py):
  - Added `PATCH /api/v1/makers/me/works/{work_id}`, `GET /api/v1/makers/me/offerings`, `POST /api/v1/makers/me/offerings`, and `PATCH /api/v1/makers/me/offerings/{offering_id}`.
  - Updated `PATCH /api/v1/makers/me`, `POST /api/v1/makers/me/works`, work edits, and offerings mutations to trigger hash-checked re-indexing and surface `offerings` + `indexed_tags` in search (`_filter_makers`).
- Updated [discover_agent.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/discover_agent.py) and [agent_runner.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/api/agent_runner.py) so query-time discovery decomposes only the buyer brief (`sources=[]`) and matches makers via pre-indexed `portfolio_skill_tags`.
- Added automatic `portfolio_skill_tags` backfill during `migrate.py --seed` in [migrate.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/db/migrate.py).
- Added [test_step2_indexer.py](file:///c:/Users/USER/Desktop/hackathons/AICatalyst/NoMoreTokens-UniversityOfColomboSchoolOfComputing/project/discovery/test_step2_indexer.py).

## Verification Results
- `.\.venv\Scripts\python.exe -m project.db.migrate --seed --smoke`: exited `0` (`makers=14, portfolio_items=17, maker_offerings=14, portfolio_skill_tags=17, accounts=2`).
- `.\.venv\Scripts\python.exe -m pytest -v`: **63 passed** (0 failed).
- `npm.cmd --prefix project/web run build`: exited `0` (`tsc --noEmit && vite build`, built in `975ms`).
