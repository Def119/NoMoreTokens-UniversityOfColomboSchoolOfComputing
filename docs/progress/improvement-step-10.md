# Progress Log — Step 10: Semantic Skill-Action Entailment Guard

## Summary of Changes
- **`project/discovery/skills.py`**:
  - Added canonical craft entailment rules (`_CRAFT_ENTAILMENT_RULES`) with process/craft allowlists, strong fabrication process checks, negation vetoes, and cross-craft passive-substrate / surface-finishing vetoes (`_FINISHING_SURFACE_RE`, `_SUBSTRATE_PREPOSITION_RE`) covering `woodwork`, `painting`, `metalwork`, `sewing`, `resin`, and `acrylic`.
  - Added `verify_skill_entailment(skill, quote, context_text=None)` to reject literal substrings whose governing verb finishes or paints a passive substrate (or clipped quotes inside such a clause) when claiming a fabrication skill.
- **`project/discovery/indexer.py`**:
  - Re-exported `verify_skill_entailment` and applied it inside `_validate_model_output()` for both `claims` and top-level `skills`/`evidence_quotes` fallback outputs.
- **`project/discovery/model_adapter.py`**:
  - Wired `verify_skill_entailment(skill_name, quote, context_text=source_text)` into `validate_interpretation()` so Gemini `interpret_brief()` tags quoting painted/finished substrates for the wrong craft are deterministically filtered.
- **New Tests**: Added `project/discovery/test_step10_skill_entailment.py` covering direct unit checks, clipped context clauses, mocked Gemini indexer claims/fallback stripping, and mocked Gemini `interpret_brief()`/`validate_interpretation()` filtering.

## Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **86 passed** (0 failures)
- `npm.cmd --prefix project/web run build` -> `tsc --noEmit && vite build` built cleanly in `1.08s`
