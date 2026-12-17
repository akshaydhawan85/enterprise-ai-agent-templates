/**
 * MCP tool definitions for the Clinical Trial Matching Agent.
 *
 * All 6 tools expose de-identified interfaces only.
 * Raw PHI never crosses the MCP boundary.
 */

import { z } from "zod";

// ── Input schemas ──────────────────────────────────────────────────────

export const SearchPatientRecordsInput = z.object({
  patientToken: z
    .string()
    .describe("De-identified patient token (e.g. PT-abc123)."),
  resourceTypes: z
    .array(z.string())
    .optional()
    .describe(
      "FHIR resource types to query: Condition, MedicationStatement, Observation, Procedure, AllergyIntolerance."
    ),
  conditionCode: z
    .string()
    .optional()
    .describe("Optional SNOMED CT or ICD-10 code to filter conditions."),
});

export const SearchClinicalTrialsInput = z.object({
  condition: z
    .string()
    .describe(
      "Medical condition to search for (e.g. 'breast cancer', 'type 2 diabetes')."
    ),
  intervention: z.string().optional().describe("Drug or intervention name."),
  status: z
    .enum([
      "NOT_YET_RECRUITING",
      "RECRUITING",
      "ENROLLING_BY_INVITATION",
      "ACTIVE_NOT_RECRUITING",
      "COMPLETED",
      "SUSPENDED",
      "TERMINATED",
      "WITHDRAWN",
    ])
    .default("RECRUITING")
    .describe("Trial recruitment status."),
  locationState: z
    .string()
    .optional()
    .describe("US state for location filtering."),
  phase: z
    .enum([
      "Early Phase 1",
      "Phase 1",
      "Phase 2",
      "Phase 3",
      "Phase 4",
      "Not Applicable",
    ])
    .optional()
    .describe("Trial phase filter."),
  maxResults: z
    .number()
    .int()
    .min(1)
    .max(50)
    .default(10)
    .describe("Maximum results to return."),
});

export const AssessEligibilityInput = z.object({
  patientToken: z.string().describe("De-identified patient token."),
  nctId: z.string().describe("ClinicalTrials.gov NCT identifier."),
  patientSummary: z
    .record(z.unknown())
    .describe("De-identified patient clinical summary."),
  eligibilityCriteria: z
    .array(
      z.object({
        criterionId: z.string(),
        category: z.enum(["inclusion", "exclusion"]),
        description: z.string(),
      })
    )
    .describe("List of eligibility criteria to assess."),
});

export const CheckContraindicationsInput = z.object({
  patientMedications: z
    .array(z.object({ code: z.string(), display: z.string() }))
    .describe("Patient's current medications."),
  patientConditions: z
    .array(z.object({ code: z.string(), display: z.string() }))
    .describe("Patient's active conditions."),
  patientAllergies: z
    .array(z.object({ code: z.string(), display: z.string() }))
    .optional()
    .describe("Patient's known allergies."),
  trialInterventions: z
    .array(z.string())
    .describe("Trial interventions / drugs."),
});

export const GetMatchingScoreInput = z.object({
  inclusionResults: z
    .array(
      z.object({
        criterionId: z.string(),
        criterionText: z.string(),
        met: z.boolean().nullable(),
        confidence: z.number(),
        evidence: z.string().optional(),
      })
    )
    .describe("Inclusion criteria assessment results."),
  exclusionResults: z
    .array(
      z.object({
        criterionId: z.string(),
        criterionText: z.string(),
        met: z.boolean().nullable(),
        confidence: z.number(),
        evidence: z.string().optional(),
      })
    )
    .describe("Exclusion criteria assessment results."),
  contraindications: z
    .array(z.string())
    .optional()
    .describe("Identified contraindications."),
});

export const RequestIRBReviewInput = z.object({
  patientToken: z.string().describe("De-identified patient token."),
  nctId: z.string().describe("ClinicalTrials.gov NCT identifier."),
  matchScore: z.number().min(0).max(1).describe("Overall match score (0-1)."),
  justification: z
    .string()
    .describe("Clinical justification for IRB review."),
  inclusionSummary: z
    .string()
    .optional()
    .describe("Summary of inclusion criteria assessment."),
  exclusionSummary: z
    .string()
    .optional()
    .describe("Summary of exclusion criteria assessment."),
});

// ── Tool definitions for MCP registration ──────────────────────────────

export interface ToolDefinition {
  name: string;
  description: string;
  inputSchema: z.ZodTypeAny;
}

export const TOOL_DEFINITIONS: ToolDefinition[] = [
  {
    name: "search_patient_records",
    description:
      "Search the EHR (FHIR R4) for a patient's de-identified clinical data " +
      "including Condition, Medication, Observation, Procedure, and AllergyIntolerance. " +
      "Returns de-identified data only — no raw PHI.",
    inputSchema: SearchPatientRecordsInput,
  },
  {
    name: "search_clinical_trials",
    description:
      "Search ClinicalTrials.gov for open clinical trials matching specified " +
      "conditions, interventions, phases, and locations.",
    inputSchema: SearchClinicalTrialsInput,
  },
  {
    name: "assess_eligibility",
    description:
      "Perform criterion-by-criterion eligibility assessment of a de-identified " +
      "patient against a clinical trial's inclusion and exclusion criteria.",
    inputSchema: AssessEligibilityInput,
  },
  {
    name: "check_contraindications",
    description:
      "Check for drug interactions and condition conflicts between the patient's " +
      "current treatment and the trial's intervention.",
    inputSchema: CheckContraindicationsInput,
  },
  {
    name: "get_matching_score",
    description:
      "Calculate a weighted eligibility score with per-criterion breakdown. " +
      "Returns overall score (0-1), inclusion/exclusion/contraindication sub-scores.",
    inputSchema: GetMatchingScoreInput,
  },
  {
    name: "request_irb_review",
    description:
      "Submit a patient-trial match for IRB committee review. Only accepts " +
      "de-identified patient tokens. Score must be >= 0.5.",
    inputSchema: RequestIRBReviewInput,
  },
];
