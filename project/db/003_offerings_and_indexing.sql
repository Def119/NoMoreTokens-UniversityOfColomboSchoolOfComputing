-- MakeWise Step 1 migration: maker offerings (rate vs. custom_est),
-- indexed portfolio skill tags (GIN-searchable), and run agent message logs.
BEGIN;

CREATE TABLE IF NOT EXISTS maker_offerings (
    offering_id TEXT PRIMARY KEY,
    maker_id TEXT NOT NULL REFERENCES makers(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    offering_kind TEXT NOT NULL CHECK (offering_kind IN ('rate', 'custom_est')),
    skill TEXT NOT NULL,
    material TEXT,
    unit TEXT NOT NULL,
    daily_rate INT CHECK (daily_rate IS NULL OR daily_rate > 0),
    available_units INT CHECK (available_units IS NULL OR available_units >= 0),
    lead_days_min INT CHECK (lead_days_min IS NULL OR lead_days_min >= 0),
    lead_days_max INT CHECK (lead_days_max IS NULL OR lead_days_max >= 0),
    unit_price_lkr INT CHECK (unit_price_lkr IS NULL OR unit_price_lkr >= 0),
    est_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_maker_offerings_maker
    ON maker_offerings (maker_id);
CREATE INDEX IF NOT EXISTS idx_maker_offerings_skill
    ON maker_offerings (skill);

CREATE TABLE IF NOT EXISTS portfolio_skill_tags (
    item_id TEXT PRIMARY KEY REFERENCES portfolio_items(id) ON DELETE CASCADE,
    maker_id TEXT NOT NULL REFERENCES makers(id) ON DELETE CASCADE,
    domain TEXT NOT NULL DEFAULT 'general',
    skills TEXT[] NOT NULL DEFAULT '{}',
    materials TEXT[] NOT NULL DEFAULT '{}',
    keywords TEXT[] NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_portfolio_tags_maker
    ON portfolio_skill_tags (maker_id);
CREATE INDEX IF NOT EXISTS idx_portfolio_tags_skills
    ON portfolio_skill_tags USING GIN (skills);
CREATE INDEX IF NOT EXISTS idx_portfolio_tags_materials
    ON portfolio_skill_tags USING GIN (materials);
CREATE INDEX IF NOT EXISTS idx_portfolio_tags_keywords
    ON portfolio_skill_tags USING GIN (keywords);

ALTER TABLE runs ADD COLUMN IF NOT EXISTS agent_messages JSONB NOT NULL DEFAULT '[]'::jsonb;

COMMIT;
