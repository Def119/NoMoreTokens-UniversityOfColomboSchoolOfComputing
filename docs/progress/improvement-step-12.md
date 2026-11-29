# Progress Log — Step 12: Firm Buyer Constraint Guard & Substitution Approval

## Summary of Changes
- **Contracts & Snapshot (`project/contracts/models.py`, `project/evaluation/frozen_snapshot.py`)**:
  - Added `strict_material: bool = True` to `Brief`, and `substitutions: list[str]` + `requires_buyer_approval: bool = False` to both `PathwaySpec` and `Assessment` (plus `_STEP1_OPTIONAL_FIELDS` defaults in `frozen_snapshot.py`).
- **Requested-Material & Substitution Detection (`project/discovery/pathways.py`, `project/discovery/discover_agent.py`)**:
  - Added `extract_requested_materials(brief)` and `detect_material_substitution(requested_materials, offered_materials, explicit_material=None)` distinguishing explicit `brief.material` mismatches vs. cross-family substitutions from free-text briefs while ignoring negated terms (like `no resin`).
  - Enabled revision-triggered alternative pathway surfacing (`allow_material_fallback`) on `DEADLINE_EXCEEDED` / `OVER_BUDGET` while annotating fallback pathways with `substitutions` and `requires_buyer_approval=True`.
- **Feasibility & LangGraph Guard (`project/feasibility/assess_agent.py`, `project/api/graph_runner.py`)**:
  - Added `apply_firm_material_guard()` and invoked it across single-pool `assess()`, multi-pathway `assess()` (with capability-aware `_pick_offering()` and `status_rank` prioritized before `sub_rank`), and `_node_assess_pathways()` in LangGraph—blocking `status="feasible"` whenever a firm requested material is substituted, forcing `status="needs_confirmation"`, `requires_buyer_approval=True`, and appending substitution warnings/trace entries.
  - Fixed `_format_revision_feedback()` in `graph_runner.py` so structured rejection codes (`DEADLINE_EXCEEDED`, `OVER_BUDGET`, `SHORTFALL`) are preserved on Pass-2 retries.
- **Web UI (`project/web/src/api.ts`, `project/web/src/MarketViews.tsx`)**:
  - Added `substitutions` and `requires_buyer_approval` fields to TypeScript contracts, `buyer approval required` pill on pathway cards, and an alert banner in `#browse` requiring buyer approval on substituted options.
- **Tests**: Added `project/feasibility/test_step12_firm_material_guard.py`.

## Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **92 passed** (0 failures)
- `npm.cmd --prefix project/web run build` -> `tsc --noEmit && vite build` built cleanly in `1.09s`
