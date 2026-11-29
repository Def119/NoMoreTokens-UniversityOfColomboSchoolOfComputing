-- MakeWise Step 14 migration: accepted project bookings and studio blocked dates.
BEGIN;

CREATE TABLE IF NOT EXISTS project_bookings (
    booking_id TEXT PRIMARY KEY,
    maker_id TEXT NOT NULL REFERENCES makers(id) ON DELETE CASCADE,
    offering_id TEXT REFERENCES maker_offerings(offering_id) ON DELETE SET NULL,
    request_id UUID REFERENCES requests(id) ON DELETE SET NULL,
    enquiry_id UUID REFERENCES enquiries(id) ON DELETE SET NULL,
    buyer_uid TEXT REFERENCES accounts(firebase_uid) ON DELETE SET NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    reserved_units INT NOT NULL DEFAULT 0 CHECK (reserved_units >= 0),
    status TEXT NOT NULL DEFAULT 'accepted' CHECK (status IN ('accepted', 'in_progress', 'completed', 'cancelled', 'blocked')),
    notes TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE INDEX IF NOT EXISTS idx_project_bookings_maker_dates
    ON project_bookings (maker_id, start_date, end_date);

CREATE INDEX IF NOT EXISTS idx_project_bookings_enquiry
    ON project_bookings (enquiry_id)
    WHERE enquiry_id IS NOT NULL;

COMMIT;
