# Role B Progress Log — Phase 0–2 Catalogue, Contracts & Model Access

**Date:** 2026-11-29  
**Owner:** Developer B (Discovery, Catalogue Seed, Evidence, Provider Adapter)  
**Branch:** `phase-1/foundation`

## Summary of Phase 0–2 Work

### 1. Contract & Field Alignment
- Verified alignment with `Brief`, `Maker`, `Candidate`, `DiscoveryResult`, and `SamplePlan` in [project/contracts/models.py](../../project/contracts/models.py) and [project/contracts/example.json](../../project/contracts/example.json).
- Preserved `None` for missing capacities, lead times, unit prices, and ratings rather than inventing default numbers.

### 2. Pilot Cafe & Textile Catalogue (`project/discovery/catalogue.py`)
- Authored `PILOT_CATALOGUE` in [project/discovery/catalogue.py](../../project/discovery/catalogue.py) containing **12 clearly labelled synthetic workshops** across all 6 proposal categories:
  - **Cafe & multi-craft:** `wood` (`rail`, `shelf`), `paint` (`sign`, `mural`), `forge` (`frame`), `cast` (`inlay`), `wood-display` (`timber-stand`), `cafe-clay` (`clay-tiles`).
  - **Textile & sewing:** `maker-x` (`sample-x`, `batch` — `120` cotton bags, `12` days, `LKR 650`), `maker-y` (`sample-y` — `80` cotton bags, `14` days, `LKR 700`), `textile-apron` (`apron-canvas` — missing reviews `rating=None`, `review_count=0`), `textile-unconfirmed` (`cotton-drawstring` — missing capacity/lead/price `None` for `needs_confirmation` testing).
  - **Ornament & arts/crafts:** `ornament-brass` (`brass-ornament`), `craft-gift` (`painted-gift`).
- Added `load_pilot_catalogue()`, `to_contract_makers()`, and deterministic `index_tags()` to index skill tags per workshop and portfolio work ID.

### 3. Model Access Check & Live Gemini Fix
- Added [project/discovery/model_adapter.py](../../project/discovery/model_adapter.py) (`check_model_access()`).
- Probed live Gemini API access with the `.env` `GEMINI_API_KEY`:
  - `gemini-2.5-flash` returned HTTP `404` (*no longer available to new users*).
  - `gemini-flash-lite-latest` responded fast and cleanly on `generateContent`; updated `DEFAULT_GEMINI_MODEL = "gemini-flash-lite-latest"`.
- Fixed a schema edge case in [project/discovery/skills.py](../../project/discovery/skills.py) where Gemini returned `"question": null` when no clarification was needed; added a `field_validator` on `Interpretation.question` to coerce `None` to `""`.

### 4. Tests ([project/discovery/test_catalogue.py](../../project/discovery/test_catalogue.py))
- Added 5 tests validating `SamplePlan.model_validate_json`, stable unique IDs, honest `None` unknowns, skill tag indexing, offline fixture mode, and null-question coercion.

## Verification Run
- Live Gemini smoke check (`MODEL_PROVIDER=gemini`, `MODEL_ID=gemini-flash-lite-latest` via `skills.interpret`): returned structured `tasks`, grounded `tags` quotes, and `question=''`.
- `.\.venv\Scripts\python.exe -m pytest -v`: **21 passed** (`7` discovery tests across `test_catalogue.py` & `test_skills.py`, plus `14` Role A API/Neon tests).
