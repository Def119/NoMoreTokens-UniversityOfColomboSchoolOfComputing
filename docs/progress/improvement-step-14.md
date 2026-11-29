# Progress Log — Step 14: Project Acceptances, Date-Range Bookings & Availability Calendar

## Summary of Changes
- **Database Migration (`project/db/006_project_bookings.sql`, `project/db/migrate.py`)**:
  - Added `project_bookings` table (`booking_id`, `maker_id`, `offering_id`, `request_id`, `enquiry_id`, `buyer_uid`, `start_date`, `end_date`, `reserved_units`, `status`, `notes`, `created_at`) with date-span constraint `end_date >= start_date` and indexes on `(maker_id, start_date, end_date)` and `enquiry_id`.
  - Updated `migrate.py --smoke` to verify `project_bookings` count.
- **Contracts & Schemas (`project/contracts/models.py`, `project/api/schemas.py`)**:
  - Added `BookingStatus`, `BookingSpec`, `BookingCreate`, `EnquiryAcceptCreate`, `BookingUpdate`, `PublicCalendarSlot`, and `MakerCalendarOut`, plus `EnquiryOut.booking`.
- **Persistence & API Endpoints (`project/api/store.py`, `project/api/routes.py`)**:
  - Added `list_active_bookings`, `list_bookings_for_maker`, `create_maker_booking`, `update_maker_booking`, and `accept_enquiry` to `MarketplaceStore`, `MemoryStore`, and `PostgresStore`, hydrating active bookings onto `EnquiryOut`.
  - Added `GET/POST /api/v1/makers/me/bookings`, `PATCH /api/v1/makers/me/bookings/{booking_id}`, `GET /api/v1/makers/{maker_id}/calendar` (privacy-safe public slots), and `POST /api/v1/enquiries/{enquiry_id}/accept`.
- **Dynamic Capacity Math (`project/feasibility/assess_agent.py`, `project/api/graph_runner.py`, `project/api/agent_runner.py`)**:
  - Added `_compute_booking_overlap()` and updated `_pick_offering()`, `_resolve_capability()`, `_assess_collaboration()`, `_assess_single_pool()`, `assess()`, and `assess_with_revision()` to subtract active overlapping booking days and reserved units from rate, `custom_est`, and legacy capabilities.
- **Visual Availability Calendar (`project/web/src/BookingCalendar.tsx`, `project/web/src/api.ts`, `project/web/src/MarketViews.tsx`)**:
  - Built timezone-safe monthly `BookingCalendar` component supporting read-only buyer view on `#maker/{id}` and interactive click-to-block / manage view on `#worker/calendar`, plus buyer quote acceptance (`Accept Quote & Schedule Dates`) on `#sent`.

## Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **93 passed, 2 skipped** (including `project/api/test_step14_bookings_and_calendar.py`)
- `npm.cmd --prefix project/web run build` -> `tsc --noEmit && vite build` succeeded cleanly (`46 modules`, `1.38s`)
