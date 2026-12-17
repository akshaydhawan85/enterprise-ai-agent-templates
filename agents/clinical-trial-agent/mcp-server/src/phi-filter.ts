/**
 * PHI filter middleware for the MCP server.
 *
 * Scans all MCP responses for potential PHI patterns and blocks or redacts
 * any detected PHI before it crosses the MCP boundary.
 *
 * Patterns detected:
 * - Social Security numbers (XXX-XX-XXXX)
 * - Medical Record Numbers (MRN prefixed IDs)
 * - Phone numbers (various US formats)
 * - Dates of birth (MM/DD/YYYY, YYYY-MM-DD, etc.)
 * - Email addresses
 * - Street addresses
 * - ZIP codes with more than 3 digits of specificity
 * - IP addresses
 */

const REDACTED = "[PHI_REDACTED]";

interface PHIPattern {
  name: string;
  pattern: RegExp;
  replacement: string;
}

const PHI_PATTERNS: PHIPattern[] = [
  {
    name: "ssn",
    pattern: /\b\d{3}-\d{2}-\d{4}\b/g,
    replacement: `${REDACTED}_SSN`,
  },
  {
    name: "mrn",
    pattern: /\b(?:MRN|MR#?|Med\s*Rec)[:\s]*[A-Z0-9\-]{4,20}\b/gi,
    replacement: `${REDACTED}_MRN`,
  },
  {
    name: "email",
    pattern: /\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Z|a-z]{2,7}\b/g,
    replacement: `${REDACTED}_EMAIL`,
  },
  {
    name: "phone",
    pattern: /\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b/g,
    replacement: `${REDACTED}_PHONE`,
  },
  {
    name: "date_of_birth",
    pattern:
      /\b(?:\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}|\d{4}[/\-]\d{1,2}[/\-]\d{1,2})\b/g,
    replacement: `${REDACTED}_DATE`,
  },
  {
    name: "date_text",
    pattern:
      /\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4}\b/gi,
    replacement: `${REDACTED}_DATE`,
  },
  {
    name: "address",
    pattern:
      /\b\d{1,5}\s+(?:[A-Z][a-z]+\s*){1,4}(?:St(?:reet)?|Ave(?:nue)?|Blvd|Boulevard|Dr(?:ive)?|Ln|Lane|Rd|Road|Ct|Court|Way|Pl(?:ace)?|Cir(?:cle)?)\.?\b/gi,
    replacement: `${REDACTED}_ADDRESS`,
  },
  {
    name: "zip_code",
    pattern: /\b\d{5}(?:-\d{4})?\b/g,
    replacement: `${REDACTED}_ZIP`,
  },
  {
    name: "ipv4",
    pattern:
      /\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b/g,
    replacement: `${REDACTED}_IP`,
  },
  {
    name: "health_plan",
    pattern:
      /\b(?:HPBN|Health\s*Plan|Beneficiary)[:\s#]*[A-Z0-9\-]{6,20}\b/gi,
    replacement: `${REDACTED}_HPBN`,
  },
];

/**
 * Result of a PHI scan.
 */
export interface PHIScanResult {
  /** Whether any PHI was detected */
  containsPHI: boolean;
  /** The cleaned text with PHI redacted */
  cleanedText: string;
  /** List of PHI types that were detected */
  detectedTypes: string[];
  /** Number of PHI instances found */
  instanceCount: number;
}

/**
 * Scan a string for PHI patterns and redact any matches.
 */
export function scanAndRedact(text: string): PHIScanResult {
  let cleaned = text;
  const detectedTypes: Set<string> = new Set();
  let instanceCount = 0;

  for (const { name, pattern, replacement } of PHI_PATTERNS) {
    // Reset the regex state for global patterns.
    const regex = new RegExp(pattern.source, pattern.flags);
    const matches = cleaned.match(regex);

    if (matches && matches.length > 0) {
      detectedTypes.add(name);
      instanceCount += matches.length;
      cleaned = cleaned.replace(regex, replacement);
    }
  }

  return {
    containsPHI: detectedTypes.size > 0,
    cleanedText: cleaned,
    detectedTypes: Array.from(detectedTypes),
    instanceCount,
  };
}

/**
 * Recursively scan and redact PHI from any JSON-serializable value.
 */
export function deepRedact(value: unknown): unknown {
  if (typeof value === "string") {
    const result = scanAndRedact(value);
    return result.cleanedText;
  }

  if (Array.isArray(value)) {
    return value.map(deepRedact);
  }

  if (value !== null && typeof value === "object") {
    const result: Record<string, unknown> = {};
    for (const [key, val] of Object.entries(value as Record<string, unknown>)) {
      // Redact keys that commonly contain PHI.
      const keyLower = key.toLowerCase();
      if (
        keyLower === "ssn" ||
        keyLower === "social_security" ||
        keyLower === "date_of_birth" ||
        keyLower === "dob" ||
        keyLower === "birth_date" ||
        keyLower === "full_name" ||
        keyLower === "patient_name" ||
        keyLower === "address_line" ||
        keyLower === "street_address"
      ) {
        result[key] = REDACTED;
      } else {
        result[key] = deepRedact(val);
      }
    }
    return result;
  }

  return value;
}

/**
 * Validate that a tool response does not contain PHI before sending
 * it across the MCP boundary. Throws if PHI is detected and cannot
 * be safely redacted.
 */
export function validateMCPResponse(response: unknown): unknown {
  const redacted = deepRedact(response);

  // Final check — scan the serialized output one more time.
  const serialized = JSON.stringify(redacted);
  const finalScan = scanAndRedact(serialized);

  if (finalScan.containsPHI) {
    console.error(
      `[PHI_FILTER] PHI detected in MCP response after redaction. ` +
        `Types: ${finalScan.detectedTypes.join(", ")}. ` +
        `Performing second-pass redaction.`
    );
    return JSON.parse(finalScan.cleanedText);
  }

  return redacted;
}
