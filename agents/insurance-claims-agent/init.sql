-- ============================================================
-- Insurance Claims Agent — Database Initialization
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ── Enums ────────────────────────────────────────────────────

CREATE TYPE claim_type AS ENUM (
    'auto_collision',
    'auto_comprehensive',
    'auto_liability',
    'property_damage',
    'bodily_injury',
    'personal_injury_protection',
    'uninsured_motorist',
    'homeowners',
    'renters',
    'commercial_property',
    'workers_compensation',
    'general_liability'
);

CREATE TYPE claim_status AS ENUM (
    'fnol',
    'under_investigation',
    'evaluation',
    'negotiation',
    'approved',
    'denied',
    'settled',
    'closed',
    'reopened',
    'litigation',
    'subrogation'
);

CREATE TYPE fraud_risk AS ENUM (
    'low',
    'medium',
    'high',
    'critical'
);

CREATE TYPE document_type AS ENUM (
    'accident_report',
    'police_report',
    'medical_record',
    'medical_bill',
    'repair_estimate',
    'photo',
    'witness_statement',
    'policy_document',
    'correspondence',
    'legal_document',
    'expert_report',
    'other'
);

CREATE TYPE payment_status AS ENUM (
    'pending',
    'approved',
    'processing',
    'issued',
    'cleared',
    'voided',
    'returned'
);

CREATE TYPE authority_level AS ENUM (
    'auto',
    'adjuster',
    'supervisor',
    'manager',
    'director'
);

-- ── Policies (reference) ─────────────────────────────────────

CREATE TABLE policies (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    policy_number     VARCHAR(30) UNIQUE NOT NULL,
    holder_name       VARCHAR(200) NOT NULL,
    holder_email      VARCHAR(200),
    holder_phone      VARCHAR(30),
    policy_type       VARCHAR(50) NOT NULL,
    effective_date    DATE NOT NULL,
    expiration_date   DATE NOT NULL,
    premium           NUMERIC(12, 2),
    coverage_limits   JSONB NOT NULL DEFAULT '{}',
    deductibles       JSONB NOT NULL DEFAULT '{}',
    exclusions        TEXT[],
    state             VARCHAR(2) NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── Claims ───────────────────────────────────────────────────

CREATE TABLE claims (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_number      VARCHAR(20) UNIQUE NOT NULL,
    policy_id         UUID NOT NULL REFERENCES policies(id),
    claim_type        claim_type NOT NULL,
    status            claim_status NOT NULL DEFAULT 'fnol',
    date_of_loss      DATE NOT NULL,
    date_reported     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    location          VARCHAR(500),
    description       TEXT NOT NULL,
    claimant_name     VARCHAR(200) NOT NULL,
    claimant_phone    VARCHAR(30),
    claimant_email    VARCHAR(200),
    assigned_adjuster VARCHAR(200),
    fraud_risk        fraud_risk DEFAULT 'low',
    fraud_score       NUMERIC(5, 4) DEFAULT 0.0,
    total_reserve     NUMERIC(14, 2) DEFAULT 0.00,
    total_paid        NUMERIC(14, 2) DEFAULT 0.00,
    authority_level   authority_level DEFAULT 'auto',
    state             VARCHAR(2),
    metadata          JSONB NOT NULL DEFAULT '{}',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_claims_status ON claims(status);
CREATE INDEX idx_claims_policy ON claims(policy_id);
CREATE INDEX idx_claims_adjuster ON claims(assigned_adjuster);
CREATE INDEX idx_claims_fraud_risk ON claims(fraud_risk);
CREATE INDEX idx_claims_date_reported ON claims(date_reported);
CREATE INDEX idx_claims_number ON claims(claim_number);

-- ── Documents ────────────────────────────────────────────────

CREATE TABLE documents (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id        UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    document_type   document_type NOT NULL,
    file_name       VARCHAR(500) NOT NULL,
    file_path       VARCHAR(1000) NOT NULL,
    file_size       BIGINT,
    mime_type       VARCHAR(100),
    extracted_text  TEXT,
    extracted_data  JSONB DEFAULT '{}',
    classification  JSONB DEFAULT '{}',
    uploaded_by     VARCHAR(200),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_documents_claim ON documents(claim_id);
CREATE INDEX idx_documents_type ON documents(document_type);

-- ── Assessments ──────────────────────────────────────────────

CREATE TABLE assessments (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id            UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    assessment_type     VARCHAR(50) NOT NULL,
    vehicle_damage      JSONB DEFAULT '{}',
    property_damage     JSONB DEFAULT '{}',
    bodily_injury       JSONB DEFAULT '{}',
    pain_suffering      JSONB DEFAULT '{}',
    total_estimated     NUMERIC(14, 2) DEFAULT 0.00,
    confidence_score    NUMERIC(5, 4) DEFAULT 0.0,
    notes               TEXT,
    assessed_by         VARCHAR(200),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_assessments_claim ON assessments(claim_id);

-- ── Fraud Indicators ─────────────────────────────────────────

CREATE TABLE fraud_indicators (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id          UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    indicator_name    VARCHAR(100) NOT NULL,
    indicator_code    VARCHAR(50) NOT NULL,
    score             NUMERIC(5, 4) NOT NULL DEFAULT 0.0,
    severity          fraud_risk NOT NULL DEFAULT 'low',
    description       TEXT,
    evidence          JSONB DEFAULT '{}',
    flagged           BOOLEAN DEFAULT FALSE,
    reviewed          BOOLEAN DEFAULT FALSE,
    reviewed_by       VARCHAR(200),
    reviewed_at       TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_fraud_claim ON fraud_indicators(claim_id);
CREATE INDEX idx_fraud_flagged ON fraud_indicators(flagged);

-- ── Reserves ─────────────────────────────────────────────────

CREATE TABLE reserves (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id            UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    reserve_type        VARCHAR(50) NOT NULL,
    amount              NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    case_reserve        NUMERIC(14, 2) DEFAULT 0.00,
    ibnr_reserve        NUMERIC(14, 2) DEFAULT 0.00,
    loss_development    NUMERIC(8, 4) DEFAULT 1.0000,
    confidence_level    NUMERIC(5, 4) DEFAULT 0.80,
    methodology         VARCHAR(100),
    notes               TEXT,
    approved_by         VARCHAR(200),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_reserves_claim ON reserves(claim_id);

-- ── Payments ─────────────────────────────────────────────────

CREATE TABLE payments (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id            UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    payment_status      payment_status NOT NULL DEFAULT 'pending',
    amount              NUMERIC(14, 2) NOT NULL,
    payment_type        VARCHAR(50) NOT NULL,
    payee_name          VARCHAR(200) NOT NULL,
    payee_address       TEXT,
    check_number        VARCHAR(50),
    reference_number    VARCHAR(100),
    approved_by         VARCHAR(200),
    approved_at         TIMESTAMPTZ,
    issued_at           TIMESTAMPTZ,
    cleared_at          TIMESTAMPTZ,
    notes               TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_payments_claim ON payments(claim_id);
CREATE INDEX idx_payments_status ON payments(payment_status);

-- ── Settlements ──────────────────────────────────────────────

CREATE TABLE settlements (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id            UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    offer_amount        NUMERIC(14, 2) NOT NULL,
    itemized_breakdown  JSONB NOT NULL DEFAULT '{}',
    demand_amount       NUMERIC(14, 2),
    counter_offer       NUMERIC(14, 2),
    final_amount        NUMERIC(14, 2),
    authority_required  authority_level NOT NULL DEFAULT 'auto',
    approved            BOOLEAN DEFAULT FALSE,
    approved_by         VARCHAR(200),
    approved_at         TIMESTAMPTZ,
    claimant_accepted   BOOLEAN,
    accepted_at         TIMESTAMPTZ,
    notes               TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_settlements_claim ON settlements(claim_id);

-- ── Subrogation ──────────────────────────────────────────────

CREATE TABLE subrogation (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id                UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    liable_party_name       VARCHAR(200),
    liable_party_insurer    VARCHAR(200),
    liable_party_policy     VARCHAR(50),
    liability_percentage    NUMERIC(5, 2) DEFAULT 0.00,
    recovery_potential      NUMERIC(14, 2) DEFAULT 0.00,
    amount_recovered        NUMERIC(14, 2) DEFAULT 0.00,
    status                  VARCHAR(50) DEFAULT 'identified',
    notes                   TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_subrogation_claim ON subrogation(claim_id);

-- ── Audit Trail ──────────────────────────────────────────────

CREATE TABLE audit_trail (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type     VARCHAR(50) NOT NULL,
    entity_id       UUID NOT NULL,
    action          VARCHAR(50) NOT NULL,
    actor           VARCHAR(200) NOT NULL,
    old_values      JSONB DEFAULT '{}',
    new_values      JSONB DEFAULT '{}',
    ip_address      VARCHAR(45),
    user_agent      TEXT,
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_entity ON audit_trail(entity_type, entity_id);
CREATE INDEX idx_audit_actor ON audit_trail(actor);
CREATE INDEX idx_audit_created ON audit_trail(created_at);

-- ── Medical Codes (reference) ────────────────────────────────

CREATE TABLE medical_codes (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code            VARCHAR(20) NOT NULL,
    code_type       VARCHAR(10) NOT NULL CHECK (code_type IN ('ICD10', 'CPT')),
    description     TEXT NOT NULL,
    category        VARCHAR(100),
    severity        INTEGER CHECK (severity BETWEEN 1 AND 5),
    avg_cost        NUMERIC(12, 2),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_medical_code ON medical_codes(code, code_type);

-- ── Seed reference medical codes ─────────────────────────────

INSERT INTO medical_codes (code, code_type, description, category, severity, avg_cost) VALUES
    ('S12.000A', 'ICD10', 'Unspecified fracture of first cervical vertebra, initial encounter', 'Cervical Fracture', 4, 45000.00),
    ('S13.4XXA', 'ICD10', 'Sprain of ligaments of cervical spine, initial encounter (Whiplash)', 'Cervical Sprain', 2, 8500.00),
    ('S06.0X0A', 'ICD10', 'Concussion without loss of consciousness, initial encounter', 'Concussion', 2, 5200.00),
    ('S06.0X1A', 'ICD10', 'Concussion with loss of consciousness 30 min or less', 'Concussion', 3, 12000.00),
    ('S82.001A', 'ICD10', 'Unspecified fracture of right tibia, initial encounter', 'Lower Leg Fracture', 3, 28000.00),
    ('S42.001A', 'ICD10', 'Fracture of unspecified part of right clavicle, initial encounter', 'Clavicle Fracture', 2, 15000.00),
    ('M54.5',   'ICD10', 'Low back pain', 'Back Pain', 2, 6500.00),
    ('M54.2',   'ICD10', 'Cervicalgia', 'Neck Pain', 2, 5800.00),
    ('S83.511A', 'ICD10', 'Sprain of anterior cruciate ligament of right knee, initial', 'Knee Injury', 3, 35000.00),
    ('S46.011A', 'ICD10', 'Strain of muscle/tendon of rotator cuff of right shoulder', 'Shoulder Injury', 3, 22000.00),
    ('99213',   'CPT', 'Office visit, established patient, low complexity', 'Office Visit', 1, 150.00),
    ('99214',   'CPT', 'Office visit, established patient, moderate complexity', 'Office Visit', 2, 250.00),
    ('99283',   'CPT', 'Emergency department visit, moderate severity', 'ER Visit', 2, 1200.00),
    ('99284',   'CPT', 'Emergency department visit, high severity', 'ER Visit', 3, 2800.00),
    ('99285',   'CPT', 'Emergency department visit, immediate threat to life', 'ER Visit', 5, 8500.00),
    ('72148',   'CPT', 'MRI lumbar spine without contrast', 'Imaging', 2, 2500.00),
    ('72141',   'CPT', 'MRI cervical spine without contrast', 'Imaging', 2, 2500.00),
    ('73721',   'CPT', 'MRI lower extremity joint without contrast', 'Imaging', 2, 2200.00),
    ('27447',   'CPT', 'Total knee arthroplasty', 'Surgery', 4, 55000.00),
    ('29881',   'CPT', 'Arthroscopy knee, surgical, with meniscectomy', 'Surgery', 3, 18000.00),
    ('97110',   'CPT', 'Therapeutic exercises, each 15 minutes', 'Physical Therapy', 1, 85.00),
    ('97140',   'CPT', 'Manual therapy techniques, each 15 minutes', 'Physical Therapy', 1, 90.00),
    ('98940',   'CPT', 'Chiropractic manipulative treatment, spinal 1-2 regions', 'Chiropractic', 1, 75.00),
    ('98941',   'CPT', 'Chiropractic manipulative treatment, spinal 3-4 regions', 'Chiropractic', 1, 95.00);

-- ── Seed sample policy ───────────────────────────────────────

INSERT INTO policies (policy_number, holder_name, holder_email, holder_phone, policy_type, effective_date, expiration_date, premium, coverage_limits, deductibles, exclusions, state) VALUES
    ('POL-2024-001234', 'John Smith', 'john.smith@email.com', '555-0101', 'auto_full',
     '2024-01-01', '2025-01-01', 2400.00,
     '{"bodily_injury_per_person": 100000, "bodily_injury_per_accident": 300000, "property_damage": 50000, "collision": 50000, "comprehensive": 50000, "medical_payments": 10000, "uninsured_motorist": 100000}',
     '{"collision": 500, "comprehensive": 250}',
     ARRAY['racing', 'commercial_use', 'intentional_damage'],
     'CA'),
    ('POL-2024-005678', 'Jane Doe', 'jane.doe@email.com', '555-0102', 'homeowners',
     '2024-03-15', '2025-03-15', 3600.00,
     '{"dwelling": 350000, "other_structures": 35000, "personal_property": 175000, "loss_of_use": 70000, "personal_liability": 300000, "medical_payments": 5000}',
     '{"all_perils": 1000, "wind_hail": 5000}',
     ARRAY['flood', 'earthquake', 'mold', 'nuclear_hazard'],
     'FL');

-- ── Trigger for updated_at ───────────────────────────────────

CREATE OR REPLACE FUNCTION update_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_claims_updated BEFORE UPDATE ON claims FOR EACH ROW EXECUTE FUNCTION update_timestamp();
CREATE TRIGGER trg_policies_updated BEFORE UPDATE ON policies FOR EACH ROW EXECUTE FUNCTION update_timestamp();
CREATE TRIGGER trg_assessments_updated BEFORE UPDATE ON assessments FOR EACH ROW EXECUTE FUNCTION update_timestamp();
CREATE TRIGGER trg_reserves_updated BEFORE UPDATE ON reserves FOR EACH ROW EXECUTE FUNCTION update_timestamp();
CREATE TRIGGER trg_payments_updated BEFORE UPDATE ON payments FOR EACH ROW EXECUTE FUNCTION update_timestamp();
CREATE TRIGGER trg_settlements_updated BEFORE UPDATE ON settlements FOR EACH ROW EXECUTE FUNCTION update_timestamp();
CREATE TRIGGER trg_subrogation_updated BEFORE UPDATE ON subrogation FOR EACH ROW EXECUTE FUNCTION update_timestamp();
