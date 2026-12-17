-- PostgreSQL initialisation script for the Regulatory Change Impact Agent.
-- Runs automatically via docker-entrypoint-initdb.d on first container start.

-- Enable useful extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Enum types
DO $$ BEGIN
    CREATE TYPE assessment_status AS ENUM ('draft', 'pending_review', 'approved', 'rejected');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE action_item_priority AS ENUM ('critical', 'high', 'medium', 'low');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE action_item_status AS ENUM ('open', 'in_progress', 'completed', 'cancelled');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- Regulations
CREATE TABLE IF NOT EXISTS regulations (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    authority     VARCHAR(20)  NOT NULL,
    jurisdiction  VARCHAR(10)  NOT NULL,
    title         VARCHAR(500) NOT NULL,
    summary       TEXT,
    effective_date DATE,
    full_text_url VARCHAR(2048),
    sections      JSONB,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_regulations_authority    ON regulations (authority);
CREATE INDEX IF NOT EXISTS idx_regulations_jurisdiction ON regulations (jurisdiction);
CREATE INDEX IF NOT EXISTS idx_regulations_effective    ON regulations (effective_date);

-- Assessments
CREATE TABLE IF NOT EXISTS assessments (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    regulation_id   UUID NOT NULL REFERENCES regulations(id),
    business_area   VARCHAR(200) NOT NULL,
    impact_score    INTEGER      NOT NULL CHECK (impact_score BETWEEN 1 AND 5),
    reasoning_chain JSONB,
    status          assessment_status NOT NULL DEFAULT 'draft',
    created_by      VARCHAR(100) NOT NULL,
    reviewed_by     VARCHAR(100),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assessments_regulation ON assessments (regulation_id);
CREATE INDEX IF NOT EXISTS idx_assessments_status     ON assessments (status);

-- Action items
CREATE TABLE IF NOT EXISTS action_items (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    assessment_id UUID NOT NULL REFERENCES assessments(id),
    description   TEXT         NOT NULL,
    owner         VARCHAR(100) NOT NULL,
    deadline      DATE         NOT NULL,
    priority      action_item_priority NOT NULL,
    status        action_item_status   NOT NULL DEFAULT 'open',
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_action_items_assessment ON action_items (assessment_id);
CREATE INDEX IF NOT EXISTS idx_action_items_deadline   ON action_items (deadline);
CREATE INDEX IF NOT EXISTS idx_action_items_status     ON action_items (status);

-- Audit entries (hash-chained)
CREATE TABLE IF NOT EXISTS audit_entries (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type   VARCHAR(50)  NOT NULL,
    entity_id     UUID         NOT NULL,
    action        VARCHAR(50)  NOT NULL,
    actor         VARCHAR(100) NOT NULL,
    timestamp     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    previous_hash VARCHAR(64),
    current_hash  VARCHAR(64)  NOT NULL,
    details       JSONB
);

CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_entries (entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_time   ON audit_entries (timestamp);

-- Auto-update updated_at on assessments
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_assessments_updated_at ON assessments;
CREATE TRIGGER trg_assessments_updated_at
    BEFORE UPDATE ON assessments
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
