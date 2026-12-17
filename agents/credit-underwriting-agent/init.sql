-- Credit Underwriting Agent — Database Schema
-- PostgreSQL initialization script

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Borrowers ------------------------------------------------------------------

CREATE TABLE borrowers (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    legal_name              VARCHAR(300) NOT NULL,
    dba_name                VARCHAR(300),
    ein                     VARCHAR(20),
    duns_number             VARCHAR(20),
    sic_code                VARCHAR(10),
    naics_code              VARCHAR(10),
    industry                VARCHAR(100),
    state                   VARCHAR(50),
    country                 CHAR(2) DEFAULT 'US',
    years_in_business       INTEGER,
    annual_revenue          NUMERIC(18, 2),
    number_of_employees     INTEGER,
    management_experience_years INTEGER,
    public_company          BOOLEAN DEFAULT FALSE,
    guarantor_name          VARCHAR(200),
    guarantor_net_worth     NUMERIC(18, 2),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ
);

CREATE INDEX idx_borrowers_name ON borrowers USING gin (to_tsvector('english', legal_name));
CREATE INDEX idx_borrowers_industry ON borrowers (industry);
CREATE INDEX idx_borrowers_sic ON borrowers (sic_code);
CREATE INDEX idx_borrowers_created ON borrowers (created_at DESC);

-- Loan Applications ----------------------------------------------------------

CREATE TABLE loan_applications (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    borrower_id             UUID NOT NULL REFERENCES borrowers(id),
    loan_type               VARCHAR(30) NOT NULL
                            CHECK (loan_type IN ('term_loan', 'revolving_credit', 'commercial_mortgage',
                                                  'equipment_finance', 'construction', 'sba',
                                                  'bridge_loan', 'letters_of_credit')),
    requested_amount        NUMERIC(18, 2) NOT NULL CHECK (requested_amount > 0),
    proposed_rate           NUMERIC(8, 6),
    proposed_term_months    INTEGER,
    purpose                 TEXT DEFAULT '',
    collateral_type         VARCHAR(100),
    collateral_value        NUMERIC(18, 2),
    ltv_ratio               NUMERIC(6, 4),
    status                  VARCHAR(30) NOT NULL DEFAULT 'draft'
                            CHECK (status IN ('draft', 'submitted', 'in_review', 'analysis_complete',
                                              'decision_pending', 'approved', 'declined', 'closed')),
    assigned_analyst        VARCHAR(100),
    financial_statements    JSONB DEFAULT '[]'::JSONB,
    credit_reports          JSONB DEFAULT '[]'::JSONB,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ,
    submitted_at            TIMESTAMPTZ
);

CREATE INDEX idx_applications_borrower ON loan_applications (borrower_id);
CREATE INDEX idx_applications_status ON loan_applications (status);
CREATE INDEX idx_applications_type ON loan_applications (loan_type);
CREATE INDEX idx_applications_created ON loan_applications (created_at DESC);
CREATE INDEX idx_applications_amount ON loan_applications (requested_amount);

-- Underwriting Analyses -------------------------------------------------------

CREATE TABLE underwriting_analyses (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    application_id          UUID NOT NULL REFERENCES loan_applications(id),
    financial_ratios        JSONB DEFAULT '[]'::JSONB,
    ratio_trends            JSONB DEFAULT '[]'::JSONB,
    scorecard               JSONB,
    stress_test             JSONB,
    industry_comparison     JSONB DEFAULT '[]'::JSONB,
    covenant_package        JSONB,
    credit_report_summary   JSONB,
    agent_narrative         TEXT,
    risk_rating             VARCHAR(20)
                            CHECK (risk_rating IN ('excellent', 'good', 'acceptable',
                                                    'watchlist', 'substandard', 'doubtful', 'loss')),
    recommended_decision    TEXT,
    approval_level          VARCHAR(20)
                            CHECK (approval_level IN ('auto', 'vp', 'svp', 'committee')),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at            TIMESTAMPTZ
);

CREATE INDEX idx_analyses_application ON underwriting_analyses (application_id);
CREATE INDEX idx_analyses_risk ON underwriting_analyses (risk_rating);
CREATE INDEX idx_analyses_created ON underwriting_analyses (created_at DESC);

-- Credit Decisions -----------------------------------------------------------

CREATE TABLE credit_decisions (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    application_id          UUID NOT NULL REFERENCES loan_applications(id),
    analysis_id             UUID REFERENCES underwriting_analyses(id),
    status                  VARCHAR(30) NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending', 'approved', 'conditionally_approved',
                                              'declined', 'withdrawn', 'expired')),
    risk_rating             VARCHAR(20)
                            CHECK (risk_rating IN ('excellent', 'good', 'acceptable',
                                                    'watchlist', 'substandard', 'doubtful', 'loss')),
    approved_amount         NUMERIC(18, 2),
    approved_rate           NUMERIC(8, 6),
    approved_term_months    INTEGER,
    conditions              TEXT[] DEFAULT '{}',
    decline_reasons         TEXT[] DEFAULT '{}',
    approval_level          VARCHAR(20)
                            CHECK (approval_level IN ('auto', 'vp', 'svp', 'committee')),
    decided_by              VARCHAR(100),
    approved_by             VARCHAR(100),
    committee_notes         TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    decided_at              TIMESTAMPTZ,
    approved_at             TIMESTAMPTZ
);

CREATE INDEX idx_decisions_application ON credit_decisions (application_id);
CREATE INDEX idx_decisions_status ON credit_decisions (status);
CREATE INDEX idx_decisions_created ON credit_decisions (created_at DESC);

-- Covenant Packages -----------------------------------------------------------

CREATE TABLE covenant_packages (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    application_id          UUID NOT NULL REFERENCES loan_applications(id),
    risk_rating             VARCHAR(20),
    covenants               JSONB DEFAULT '[]'::JSONB,
    notes                   TEXT[] DEFAULT '{}',
    generated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_covenants_application ON covenant_packages (application_id);

-- Audit Log ------------------------------------------------------------------

CREATE TABLE audit_log (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type             VARCHAR(50) NOT NULL,
    entity_id               UUID NOT NULL,
    action                  VARCHAR(50) NOT NULL,
    actor                   VARCHAR(100) NOT NULL,
    previous_state          JSONB,
    new_state               JSONB,
    metadata                JSONB DEFAULT '{}'::JSONB,
    timestamp               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    previous_hash           VARCHAR(64),
    entry_hash              VARCHAR(64) NOT NULL
);

CREATE INDEX idx_audit_entity ON audit_log (entity_type, entity_id);
CREATE INDEX idx_audit_actor ON audit_log (actor);
CREATE INDEX idx_audit_timestamp ON audit_log (timestamp DESC);
CREATE INDEX idx_audit_hash ON audit_log (entry_hash);

-- Trigger: Prevent audit log modification ------------------------------------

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
