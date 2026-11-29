# Progress Log — Step 15: Modal-Driven Workflow & Clean Progressive-Disclosure UI/UX

## Summary of Changes
- **Accessible UI Primitives (`project/web/src/UiPrimitives.tsx`, `project/web/src/style.css`)**:
  - Built reusable `Modal`, `SlideDrawer`, and `StepIndicator` components with `role="dialog"`, `aria-modal="true"`, `Esc` key dismiss, backdrop click dismiss, body scroll lock, focus capture, and focus restoration on close.
  - Added CSS design tokens, `.composer-row`, `.chip-row`, `.step-indicator`, modal/drawer overlays, and monthly calendar grid styling in `project/web/src/style.css`.
- **Buyer Progressive-Disclosure Refactor (`project/web/src/MarketViews.tsx`)**:
  - Added `StepIndicator` (`Describe idea` → `Compare pathways` → `Contact workshop` → `Schedule dates`).
  - Simplified `#browse` to a single-row brief composer with quick scenario chips and active constraint chips, moving `quantity`, `unit`, `material`, `deadline_days`, `budget_lkr`, `divisible`, `parallel_stages`, `strict_material`, and refinement notes into a focused **Constraints & Refinement Modal**.
  - Moved agent trace logs, LangGraph `agent_messages`, and candidate `score_breakdown` into a **"Why / Agent Trace"** `SlideDrawer`, and material substitution warnings into a **"Buyer approval — substitution review"** `Modal`.
  - Replaced the inline bottom-of-page form on `#maker/{id}` with **"Request Quote"** and **"Ask Question"** triggers opening an **Enquiry Composer Modal** (plus per-work **"Enquire"** triggers) alongside the read-only **Workshop availability calendar**.
  - Added **"Accept Quote & Schedule Dates"** modal on `#sent` for replied quotations.
- **Maker Workspace Modal Refactor (`project/web/src/MarketViews.tsx`)**:
  - Separated `#worker/profile`, `#worker/showcase`, `#worker/calendar`, and `#worker/inbox` around scannable summary cards and dedicated modals: **Edit Studio Profile**, **Add / Edit Service Offering**, **Add / Edit Portfolio Work**, **Block Calendar Dates** (with click-to-block from `BookingCalendar`), **Manage Scheduled Booking**, and **Reply to Client Enquiry**.

## Verification
- `npm.cmd --prefix project/web run build` -> `tsc --noEmit && vite build` passed (`46 modules`, `1.38s`)
- `.\.venv\Scripts\python.exe -m pytest -q` -> **93 passed, 2 skipped** (Neon PostgreSQL integration tests skipped without `DATABASE_URL`)
- **Live Chrome DevTools E2E Verification (`http://localhost:5173`, API on `:8000`):**
  - **Buyer `#browse`**: Tested `"Custom shiny award (pathways)"` chip, Constraints modal (`Apply & evaluate`), 6 selectable pathways (`4 feasible`, `2 needs_confirmation`), `StepIndicator`, and `"Why / Agent Trace"` `SlideDrawer`.
  - **Buyer `#maker/maker-x`**: Verified read-only monthly calendar (`Prev` / `Today` / `Next`) and sent a `Quotation` enquiry (`"200 cotton tote bags in 10 days"`) via the **Enquiry Composer Modal**.
  - **Maker `#worker/profile`, `#worker/showcase`, `#worker/calendar`, `#worker/inbox`**: Verified summary cards and **Edit Studio Profile**, **Add Service Offering**, **Add Portfolio Work** modals; blocked `2026-12-28`–`2026-12-29` via **Block studio calendar dates** modal; replied to the buyer's quotation (`LKR 130,000`, `7 days`, `50% advance`) via **Reply to Client** modal.
  - **Buyer Quote Acceptance & Calendar Sync (`#sent` -> `#maker/maker-x`)**: Accepted quote for `2026-11-29`–`2026-12-05` (`200` units), confirmed `SCHEDULED` badge on `#sent`, and verified booked project dates highlighted on `#maker/maker-x` read-only calendar (`November 2026`: 2 booked, `December 2026`: 5 booked, 2 blocked).
  - **Network & Console Audit**: All 216 network requests (`:8000/api/...` and `:5173/...`) succeeded (`200`/`201`/`304`); zero MakeWise console errors.
