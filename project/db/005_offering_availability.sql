-- MakeWise Step 11 migration: booked days, booked units, and open-slot confirmation on maker_offerings.
BEGIN;

ALTER TABLE maker_offerings
    ADD COLUMN IF NOT EXISTS booked_days INT NOT NULL DEFAULT 0 CHECK (booked_days >= 0),
    ADD COLUMN IF NOT EXISTS booked_units INT NOT NULL DEFAULT 0 CHECK (booked_units >= 0),
    ADD COLUMN IF NOT EXISTS capacity_confirmed BOOLEAN NOT NULL DEFAULT true;

COMMIT;
