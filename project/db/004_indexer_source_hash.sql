-- MakeWise Step 2 migration: track source_hash and verified literal evidence_quotes
-- on portfolio_skill_tags so edits automatically invalidate stale index entries.
BEGIN;

ALTER TABLE portfolio_skill_tags
    ADD COLUMN IF NOT EXISTS source_hash TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS evidence_quotes TEXT[] NOT NULL DEFAULT '{}';

COMMIT;
