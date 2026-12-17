-- KYC/AML Agent — Database Schema
-- PostgreSQL initialization script

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ── Customers ──────────────────────────────────────────────────────────────

CREATE TABLE customers (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    full_name       VARCHAR(200) NOT NULL,
    date_of_birth   DATE,
    nationality     CHAR(2),
    country_of_residence CHAR(2),
    id_document_type VARCHAR(50),
    id_document_number VARCHAR(100),
    address         TEXT,
    business_type   VARCHAR(100),
    industry        VARCHAR(100),
    email           VARCHAR(255),
    phone           VARCHAR(50),
    employer        VARCHAR(200),
    source_of_funds VARCHAR(200),
    expected_transaction_volume NUMERIC(18, 2),
    account_open_date DATE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);

CREATE INDEX idx_customers_name ON customers USING gin (to_tsvector('english', full_name));
CREATE INDEX idx_customers_nationality ON customers (nationality);
CREATE INDEX idx_customers_created ON customers (created_at DESC);

-- ── Screenings ─────────────────────────────────────────────────────────────

CREATE TABLE screenings (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id     UUID NOT NULL REFERENCES customers(id),
    status          VARCHAR(20) NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'in_progress', 'completed', 'failed')),
    risk_level      VARCHAR(20)
                    CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    risk_score      INTEGER CHECK (risk_score BETWEEN 0 AND 100),
    analyst_id      VARCHAR(100),
    sanctions_results   JSONB DEFAULT '[]'::JSONB,
    pep_results         JSONB DEFAULT '[]'::JSONB,
    adverse_media_results JSONB DEFAULT '[]'::JSONB,
    transaction_analysis JSONB,
    risk_breakdown      JSONB,
    agent_reasoning     TEXT,
    recommended_action  TEXT,
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

CREATE INDEX idx_screenings_customer ON screenings (customer_id);
CREATE INDEX idx_screenings_status ON screenings (status);
CREATE INDEX idx_screenings_risk ON screenings (risk_level);
CREATE INDEX idx_screenings_created ON screenings (created_at DESC);

-- ── Alerts ─────────────────────────────────────────────────────────────────

CREATE TABLE alerts (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    screening_id    UUID NOT NULL REFERENCES screenings(id),
    customer_id     UUID NOT NULL REFERENCES customers(id),
    customer_name   VARCHAR(200) NOT NULL,
    risk_level      VARCHAR(20) NOT NULL
                    CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    risk_score      INTEGER NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
    alert_type      VARCHAR(50) NOT NULL,
    summary         TEXT NOT NULL,
    details         JSONB DEFAULT '{}'::JSONB,
    status          VARCHAR(20) NOT NULL DEFAULT 'new'
                    CHECK (status IN ('new', 'acknowledged', 'investigating', 'escalated', 'resolved', 'false_positive')),
    assigned_to     VARCHAR(100),
    acknowledged_by VARCHAR(100),
    acknowledged_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);

CREATE INDEX idx_alerts_status ON alerts (status);
CREATE INDEX idx_alerts_risk ON alerts (risk_level);
CREATE INDEX idx_alerts_customer ON alerts (customer_id);
CREATE INDEX idx_alerts_created ON alerts (created_at DESC);

-- ── Cases ──────────────────────────────────────────────────────────────────

CREATE TABLE cases (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id     UUID NOT NULL REFERENCES customers(id),
    customer_name   VARCHAR(200) NOT NULL,
    alert_ids       UUID[] DEFAULT '{}',
    screening_ids   UUID[] DEFAULT '{}',
    status          VARCHAR(20) NOT NULL DEFAULT 'new'
                    CHECK (status IN ('new', 'investigating', 'escalated', 'resolved', 'sar_filed', 'closed')),
    risk_level      VARCHAR(20) NOT NULL
                    CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    assigned_to     VARCHAR(100),
    summary         TEXT NOT NULL,
    evidence        JSONB DEFAULT '[]'::JSONB,
    notes           TEXT[] DEFAULT '{}',
    escalated_to    VARCHAR(100),
    escalation_reason TEXT,
    resolution      TEXT,
    sar_id          UUID,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ,
    closed_at       TIMESTAMPTZ
);

CREATE INDEX idx_cases_status ON cases (status);
CREATE INDEX idx_cases_risk ON cases (risk_level);
CREATE INDEX idx_cases_customer ON cases (customer_id);
CREATE INDEX idx_cases_created ON cases (created_at DESC);

-- ── SARs (Suspicious Activity Reports) ─────────────────────────────────────

CREATE TABLE sars (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id         UUID NOT NULL REFERENCES cases(id),
    customer_id     UUID NOT NULL REFERENCES customers(id),
    customer_name   VARCHAR(200) NOT NULL,
    filing_type     VARCHAR(20) NOT NULL DEFAULT 'initial'
                    CHECK (filing_type IN ('initial', 'continuing', 'joint')),
    status          VARCHAR(20) NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft', 'review', 'approved', 'filed', 'acknowledged')),
    amount_involved NUMERIC(18, 2),
    activity_start_date DATE,
    activity_end_date   DATE,
    suspicious_activity_types TEXT[] DEFAULT '{}',
    narrative       JSONB,
    law_enforcement_contact BOOLEAN DEFAULT FALSE,
    filing_institution VARCHAR(200) DEFAULT 'Compliance Department',
    prepared_by     VARCHAR(100),
    reviewed_by     VARCHAR(100),
    filed_at        TIMESTAMPTZ,
    fincen_confirmation VARCHAR(100),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);

CREATE INDEX idx_sars_status ON sars (status);
CREATE INDEX idx_sars_case ON sars (case_id);
CREATE INDEX idx_sars_customer ON sars (customer_id);
CREATE INDEX idx_sars_created ON sars (created_at DESC);

-- ── Audit Log ──────────────────────────────────────────────────────────────

CREATE TABLE audit_log (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type     VARCHAR(50) NOT NULL,
    entity_id       UUID NOT NULL,
    action          VARCHAR(50) NOT NULL,
    actor           VARCHAR(100) NOT NULL,
    previous_state  JSONB,
    new_state       JSONB,
    metadata        JSONB DEFAULT '{}'::JSONB,
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    previous_hash   VARCHAR(64),
    entry_hash      VARCHAR(64) NOT NULL
);

-- Hash chain is append-only; no UPDATE or DELETE should ever occur
CREATE INDEX idx_audit_entity ON audit_log (entity_type, entity_id);
CREATE INDEX idx_audit_actor ON audit_log (actor);
CREATE INDEX idx_audit_timestamp ON audit_log (timestamp DESC);
CREATE INDEX idx_audit_hash ON audit_log (entry_hash);

-- ── Trigger: Prevent audit log modification ────────────────────────────────

CREATE OR REPLACE FUNCTION prevent_audit_modification()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Audit log entries are immutable and cannot be modified or deleted';
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER audit_log_immutable_update
    BEFORE UPDATE ON audit_log
    FOR EACH ROW
    EXECUTE FUNCTION prevent_audit_modification();

CREATE TRIGGER audit_log_immutable_delete
    BEFORE DELETE ON audit_log
    FOR EACH ROW
    EXECUTE FUNCTION prevent_audit_modification();
