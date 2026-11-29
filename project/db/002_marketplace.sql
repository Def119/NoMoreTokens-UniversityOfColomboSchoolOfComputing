-- Additive migration extending the foundation schema for the two-sided MakeWise MVP.
BEGIN;

ALTER TABLE makers
    ADD COLUMN IF NOT EXISTS display_name text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS craft text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS locality text NOT NULL DEFAULT 'Colombo',
    ADD COLUMN IF NOT EXISTS services text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS bio text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

ALTER TABLE portfolio_items
    ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'Project' CHECK (kind IN ('Product', 'Project')),
    ADD COLUMN IF NOT EXISTS title text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now();

ALTER TABLE requests
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

CREATE TABLE IF NOT EXISTS enquiries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    buyer_uid text NOT NULL REFERENCES accounts(firebase_uid),
    maker_id text NOT NULL REFERENCES makers(id),
    kind text NOT NULL CHECK (kind IN ('Information', 'Quotation')),
    idea text NOT NULL,
    work_id text REFERENCES portfolio_items(id),
    request_id uuid REFERENCES requests(id),
    status text NOT NULL DEFAULT 'sent' CHECK (status IN ('sent', 'replied')),
    reply_text text NOT NULL DEFAULT '',
    indicative_price_lkr integer CHECK (indicative_price_lkr IS NULL OR indicative_price_lkr >= 0),
    terms text NOT NULL DEFAULT '',
    timing text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    replied_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_portfolio_items_maker ON portfolio_items(maker_id);
CREATE INDEX IF NOT EXISTS idx_requests_buyer ON requests(buyer_uid, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_enquiries_buyer ON enquiries(buyer_uid, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_enquiries_maker ON enquiries(maker_id, created_at DESC);

COMMIT;
