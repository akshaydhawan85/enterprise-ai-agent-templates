-- Prior Authorization Agent — Database Schema
-- PostgreSQL initialization script

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- -- Patients ----------------------------------------------------------------

CREATE TABLE patients (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fhir_id             VARCHAR(100),
    mrn                 VARCHAR(50),
    first_name          VARCHAR(100) NOT NULL,
    last_name           VARCHAR(100) NOT NULL,
    date_of_birth       DATE NOT NULL,
    gender              VARCHAR(20),
    address             TEXT,
    phone               VARCHAR(50),
    email               VARCHAR(255),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ
);

CREATE INDEX idx_patients_name ON patients USING gin (to_tsvector('english', first_name || ' ' || last_name));
CREATE INDEX idx_patients_mrn ON patients (mrn);
CREATE INDEX idx_patients_created ON patients (created_at DESC);

-- -- Auth Requests -----------------------------------------------------------

CREATE TABLE auth_requests (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id              UUID NOT NULL REFERENCES patients(id),
    payer_id                VARCHAR(50) NOT NULL,
    payer_name              VARCHAR(200) NOT NULL,
    member_id               VARCHAR(100) NOT NULL,
    group_number            VARCHAR(100),
    plan_id                 VARCHAR(100),
    plan_name               VARCHAR(200),
    plan_type               VARCHAR(20),
    service_type            VARCHAR(30) NOT NULL
                            CHECK (service_type IN ('medication', 'procedure', 'imaging', 'dme', 'inpatient', 'outpatient', 'behavioral_health', 'home_health', 'genetic_testing', 'specialty_referral')),
    urgency                 VARCHAR(20) NOT NULL DEFAULT 'standard'
                            CHECK (urgency IN ('urgent', 'standard', 'retrospective')),
    status                  VARCHAR(20) NOT NULL DEFAULT 'draft'
                            CHECK (status IN ('draft', 'submitted', 'in_review', 'approved', 'denied', 'appeal', 'expired', 'cancelled')),
    payer_decision          VARCHAR(20)
                            CHECK (payer_decision IN ('approved', 'denied', 'pending', 'partial', 'modified', 'cancelled')),
    payer_reference_number  VARCHAR(100),
    payer_response_date     TIMESTAMPTZ,
    denial_reasons          TEXT[] DEFAULT '{}',
    appeal_count            INTEGER DEFAULT 0,
    requesting_provider_npi VARCHAR(20),
    requesting_provider_name VARCHAR(200),
    servicing_provider_npi  VARCHAR(20),
    facility_npi            VARCHAR(20),
    diagnoses               JSONB DEFAULT '[]'::JSONB,
    procedures              JSONB DEFAULT '[]'::JSONB,
    medications             JSONB DEFAULT '[]'::JSONB,
    clinical_evidence       JSONB DEFAULT '[]'::JSONB,
    clinical_notes          TEXT,
    medical_necessity       JSONB,
    rule_match              JSONB,
    agent_reasoning         TEXT,
    submitted_at            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ,
    expires_at              TIMESTAMPTZ
);

CREATE INDEX idx_auth_requests_patient ON auth_requests (patient_id);
CREATE INDEX idx_auth_requests_status ON auth_requests (status);
CREATE INDEX idx_auth_requests_urgency ON auth_requests (urgency);
CREATE INDEX idx_auth_requests_payer ON auth_requests (payer_id);
CREATE INDEX idx_auth_requests_created ON auth_requests (created_at DESC);
CREATE INDEX idx_auth_requests_payer_ref ON auth_requests (payer_reference_number);

-- -- Reviews -----------------------------------------------------------------

CREATE TABLE reviews (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    auth_request_id     UUID NOT NULL REFERENCES auth_requests(id),
    reviewer            VARCHAR(100) NOT NULL,
    action              VARCHAR(20) NOT NULL
                        CHECK (action IN ('approve', 'deny', 'escalate', 'request_info', 'peer_review')),
    reasoning           TEXT NOT NULL,
    medical_necessity   JSONB,
    rule_match          JSONB,
    confidence_score    NUMERIC(3, 2) CHECK (confidence_score BETWEEN 0 AND 1),
    timestamp           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_reviews_auth ON reviews (auth_request_id);
CREATE INDEX idx_reviews_timestamp ON reviews (timestamp DESC);

-- -- Appeals -----------------------------------------------------------------

CREATE TABLE appeals (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    auth_request_id         UUID NOT NULL REFERENCES auth_requests(id),
    appeal_number           INTEGER NOT NULL DEFAULT 1,
    denial_reasons          TEXT[] DEFAULT '{}',
    clinical_argument       TEXT NOT NULL,
    cited_evidence          TEXT[] DEFAULT '{}',
    peer_reviewed_references TEXT[] DEFAULT '{}',
    full_letter             TEXT NOT NULL,
    generated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_appeals_auth ON appeals (auth_request_id);
CREATE INDEX idx_appeals_generated ON appeals (generated_at DESC);

-- -- Turnaround Records ------------------------------------------------------

CREATE TABLE turnaround_records (
    auth_request_id     UUID PRIMARY KEY REFERENCES auth_requests(id),
    urgency             VARCHAR(20) NOT NULL,
    sla_hours           INTEGER NOT NULL,
    submitted_at        TIMESTAMPTZ NOT NULL,
    resolved_at         TIMESTAMPTZ,
    elapsed_hours       NUMERIC(10, 1),
    within_sla          BOOLEAN,
    payer_id            VARCHAR(50) NOT NULL,
    payer_name          VARCHAR(200) NOT NULL
);

CREATE INDEX idx_turnaround_urgency ON turnaround_records (urgency);
CREATE INDEX idx_turnaround_payer ON turnaround_records (payer_id);
CREATE INDEX idx_turnaround_sla ON turnaround_records (within_sla);

-- -- Audit Log ---------------------------------------------------------------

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

-- -- Trigger: Prevent audit log modification ---------------------------------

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
