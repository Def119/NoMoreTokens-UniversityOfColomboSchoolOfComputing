-- Run once against the team's development Neon database.
BEGIN;
CREATE TABLE accounts (
    firebase_uid text PRIMARY KEY,
    role text NOT NULL CHECK (role IN ('buyer', 'maker'))
);
CREATE TABLE makers (
    id text PRIMARY KEY,
    owner_uid text UNIQUE REFERENCES accounts(firebase_uid),
    capabilities jsonb NOT NULL
);
CREATE TABLE portfolio_items (
    id text PRIMARY KEY,
    maker_id text NOT NULL REFERENCES makers(id),
    description text NOT NULL
);
CREATE TABLE requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    buyer_uid text NOT NULL REFERENCES accounts(firebase_uid),
    brief jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id uuid NOT NULL REFERENCES requests(id),
    result jsonb NOT NULL,
    trace jsonb NOT NULL,
    decision text CHECK (decision IN ('quote_requested', 'approved')),
    created_at timestamptz NOT NULL DEFAULT now()
);
COMMIT;
