"""Patent claim parsing and structural analysis.

Parses patent claims into structural elements: preamble, transitional phrase,
body/limitations. Handles independent and dependent claims, means-plus-function
identification, and claim scope assessment.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class TransitionalPhraseType(str, Enum):
    COMPRISING = "comprising"
    CONSISTING_OF = "consisting_of"
    CONSISTING_ESSENTIALLY_OF = "consisting_essentially_of"


@dataclass
class ClaimLimitation:
    """A single limitation/element within a claim body."""

    index: int
    text: str
    is_method_step: bool = False
    is_means_plus_function: bool = False
    function_description: str = ""
    corresponding_structure: str = ""
    references: List[str] = field(default_factory=list)  # references to other elements


@dataclass
class ParsedClaim:
    """Fully parsed patent claim with structural elements."""

    claim_number: int
    full_text: str
    is_independent: bool
    parent_claim_number: Optional[int] = None
    preamble: str = ""
    transitional_phrase: Optional[TransitionalPhraseType] = None
    body_text: str = ""
    limitations: List[ClaimLimitation] = field(default_factory=list)
    is_method_claim: bool = False
    is_means_plus_function: bool = False
    scope_breadth: float = 0.5  # 0.0 narrow -> 1.0 broad
    dependent_claim_numbers: List[int] = field(default_factory=list)

    @property
    def claim_type(self) -> str:
        return "independent" if self.is_independent else "dependent"

    @property
    def limitation_count(self) -> int:
        return len(self.limitations)

    def get_all_limitations(self, all_claims: Dict[int, "ParsedClaim"]) -> List[ClaimLimitation]:
        """Get all limitations including inherited from parent claim."""
        if self.is_independent:
            return self.limitations[:]

        inherited = []
        if self.parent_claim_number and self.parent_claim_number in all_claims:
            parent = all_claims[self.parent_claim_number]
            inherited = parent.get_all_limitations(all_claims)
        return inherited + self.limitations


class ClaimAnalyzer:
    """Parses and analyzes patent claims."""

    # Transitional phrase patterns (order matters for matching)
    TRANSITIONAL_PATTERNS = [
        (r"\bconsisting\s+essentially\s+of\b", TransitionalPhraseType.CONSISTING_ESSENTIALLY_OF),
        (r"\bconsisting\s+of\b", TransitionalPhraseType.CONSISTING_OF),
        (r"\bcomprising\b", TransitionalPhraseType.COMPRISING),
        (r"\bwhich\s+comprises\b", TransitionalPhraseType.COMPRISING),
        (r"\bcharacterized\s+in\s+that\b", TransitionalPhraseType.COMPRISING),
        (r"\bincluding\b", TransitionalPhraseType.COMPRISING),
    ]

    # Means-plus-function patterns
    MEANS_PLUS_FUNCTION_PATTERNS = [
        r"\bmeans\s+for\s+(\w+ing)\b",
        r"\bstep\s+for\s+(\w+ing)\b",
        r"\bmodule\s+for\s+(\w+ing)\b",
        r"\bmechanism\s+for\s+(\w+ing)\b",
    ]

    # Method claim indicators
    METHOD_INDICATORS = [
        r"\bmethod\b",
        r"\bprocess\b",
        r"\bstep\s+of\b",
        r"\bsteps\s+of\b",
        r"\bprocedure\b",
    ]

    # Claim number extraction
    CLAIM_NUMBER_PATTERN = re.compile(
        r"^\s*(\d+)\.\s*(.*)", re.DOTALL
    )

    # Dependent claim reference patterns
    DEPENDENT_PATTERNS = [
        re.compile(r"(?:the|a)\s+(?:method|system|apparatus|device|composition|compound|article)\s+(?:of|according\s+to)\s+claim\s+(\d+)", re.IGNORECASE),
        re.compile(r"claim\s+(\d+)\s*,?\s*(?:wherein|where|further|additionally)", re.IGNORECASE),
        re.compile(r"(?:as\s+)?(?:set\s+forth|recited|defined|described)\s+in\s+claim\s+(\d+)", re.IGNORECASE),
    ]

    def __init__(self, bedrock_client: Optional[Any] = None):
        self.bedrock_client = bedrock_client

    def parse_claims_text(self, claims_text: str) -> List[ParsedClaim]:
        """Parse a full claims section into individual structured claims."""
        raw_claims = self._split_claims(claims_text)
        parsed: Dict[int, ParsedClaim] = {}

        for raw in raw_claims:
            claim = self._parse_single_claim(raw)
            if claim:
                parsed[claim.claim_number] = claim

        # Resolve dependencies
        self._resolve_dependencies(parsed)

        # Assess scope
        for claim in parsed.values():
            claim.scope_breadth = self._assess_scope(claim, parsed)

        return sorted(parsed.values(), key=lambda c: c.claim_number)

    def _split_claims(self, claims_text: str) -> List[str]:
        """Split a claims section into individual claim texts."""
        claims: List[str] = []
        # Split by claim number pattern at start of line
        parts = re.split(r"\n\s*(?=\d+\.\s)", claims_text.strip())

        for part in parts:
            part = part.strip()
            if not part:
                continue
            match = self.CLAIM_NUMBER_PATTERN.match(part)
            if match:
                claims.append(part)
            elif claims:
                # Continuation of previous claim
                claims[-1] += " " + part

        return claims

    def _parse_single_claim(self, claim_text: str) -> Optional[ParsedClaim]:
        """Parse a single claim into structural components."""
        match = self.CLAIM_NUMBER_PATTERN.match(claim_text.strip())
        if not match:
            return None

        claim_number = int(match.group(1))
        body = match.group(2).strip()

        # Find transitional phrase
        transitional, split_pos = self._find_transitional_phrase(body)

        # Dependency and claim category are stated in the opening ("The system of claim 6, wherein",
        # "A method for ..."). A claim-number reference deeper in the body, like "perform the method
        # of claim 1", made independent system claims look like dependent method claims.
        opening = body[:split_pos] if split_pos >= 0 else re.split(r"\bwherein\b", body, maxsplit=1, flags=re.IGNORECASE)[0]

        # Determine if dependent
        parent_number = self._find_parent_claim(opening)
        is_independent = parent_number is None

        # Split into preamble and body
        if split_pos >= 0:
            preamble = body[:split_pos].strip()
            claim_body = body[split_pos:].strip()
            # Remove the transitional phrase from the start of the body
            for pattern, tp_type in self.TRANSITIONAL_PATTERNS:
                claim_body = re.sub(f"^{pattern}", "", claim_body, flags=re.IGNORECASE).strip()
                if tp_type == transitional:
                    break
        else:
            preamble = ""
            claim_body = body

        # Detect method claim
        is_method = self._is_method_claim(opening)

        # Parse limitations
        limitations = self._parse_limitations(claim_body, is_method)

        # Detect means-plus-function
        has_mpf = any(lim.is_means_plus_function for lim in limitations)

        return ParsedClaim(
            claim_number=claim_number,
            full_text=claim_text.strip(),
            is_independent=is_independent,
            parent_claim_number=parent_number,
            preamble=preamble,
            transitional_phrase=transitional,
            body_text=claim_body,
            limitations=limitations,
            is_method_claim=is_method,
            is_means_plus_function=has_mpf,
        )

    def _find_parent_claim(self, text: str) -> Optional[int]:
        """Find the parent claim number if this is a dependent claim."""
        for pattern in self.DEPENDENT_PATTERNS:
            match = pattern.search(text)
            if match:
                return int(match.group(1))
        return None

    def _find_transitional_phrase(self, text: str) -> Tuple[Optional[TransitionalPhraseType], int]:
        """Find the transitional phrase and its position in the claim text."""
        for pattern, tp_type in self.TRANSITIONAL_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return tp_type, match.start()
        return None, -1

    def _is_method_claim(self, text: str) -> bool:
        """Determine if a claim is a method/process claim."""
        text_lower = text.lower()
        return any(re.search(pattern, text_lower) for pattern in self.METHOD_INDICATORS)

    def _parse_limitations(self, body: str, is_method: bool) -> List[ClaimLimitation]:
        """Parse claim body into individual limitation elements."""
        limitations: List[ClaimLimitation] = []

        # Split by semicolons or line breaks with element markers
        parts = re.split(r";\s*(?:\n\s*)?|(?:\n\s*)", body)
        if len(parts) <= 1:
            # Try splitting by common limitation delimiters
            parts = re.split(r";\s*|(?<=\.)(?=\s*[a-z])", body)

        for idx, part in enumerate(parts):
            part = part.strip().rstrip(";.,")
            if not part or len(part) < 5:
                continue

            # Detect means-plus-function
            is_mpf = False
            function_desc = ""
            for mpf_pattern in self.MEANS_PLUS_FUNCTION_PATTERNS:
                mpf_match = re.search(mpf_pattern, part, re.IGNORECASE)
                if mpf_match:
                    is_mpf = True
                    function_desc = mpf_match.group(0)
                    break

            is_step = is_method and bool(re.search(r"\b\w+ing\b", part.split()[0] if part.split() else ""))

            limitation = ClaimLimitation(
                index=idx,
                text=part,
                is_method_step=is_step,
                is_means_plus_function=is_mpf,
                function_description=function_desc,
            )
            limitations.append(limitation)

        return limitations

    def _resolve_dependencies(self, claims: Dict[int, ParsedClaim]) -> None:
        """Build the dependency tree between claims."""
        for claim in claims.values():
            if claim.parent_claim_number and claim.parent_claim_number in claims:
                parent = claims[claim.parent_claim_number]
                parent.dependent_claim_numbers.append(claim.claim_number)

    def _assess_scope(self, claim: ParsedClaim, all_claims: Dict[int, ParsedClaim]) -> float:
        """Assess the breadth of claim scope (0.0 = narrow, 1.0 = broad)."""
        score = 0.5

        # Independent claims tend to be broader
        if claim.is_independent:
            score += 0.15
        else:
            score -= 0.15

        # Fewer limitations = broader
        all_lims = claim.get_all_limitations(all_claims)
        lim_count = len(all_lims)
        if lim_count <= 3:
            score += 0.15
        elif lim_count <= 6:
            score += 0.05
        elif lim_count > 10:
            score -= 0.15

        # "Comprising" is broader than "consisting of"
        if claim.transitional_phrase == TransitionalPhraseType.COMPRISING:
            score += 0.1
        elif claim.transitional_phrase == TransitionalPhraseType.CONSISTING_OF:
            score -= 0.15
        elif claim.transitional_phrase == TransitionalPhraseType.CONSISTING_ESSENTIALLY_OF:
            score -= 0.05

        # Means-plus-function narrows scope (limited to disclosed structure + equivalents)
        if claim.is_means_plus_function:
            score -= 0.1

        # Many dependents suggests the independent is valuable (broad)
        if claim.is_independent and len(claim.dependent_claim_numbers) > 5:
            score += 0.05

        return max(0.0, min(1.0, score))

    # -----------------------------------------------------------------------
    # Claim comparison utilities
    # -----------------------------------------------------------------------
    def extract_key_elements(self, claim: ParsedClaim) -> List[str]:
        """Extract key technical elements from a claim for comparison."""
        elements: List[str] = []
        for lim in claim.limitations:
            # Extract noun phrases as key elements (simplified)
            words = lim.text.split()
            # Group significant words
            current = []
            for word in words:
                if len(word) > 3 and word[0].islower():
                    current.append(word)
                elif current:
                    elements.append(" ".join(current))
                    current = []
            if current:
                elements.append(" ".join(current))
        return elements

    def compare_claims(
        self, claim_a: ParsedClaim, claim_b: ParsedClaim
    ) -> Dict[str, Any]:
        """Compare two claims and identify overlapping/diverging elements."""
        elements_a = set(self.extract_key_elements(claim_a))
        elements_b = set(self.extract_key_elements(claim_b))

        common = elements_a & elements_b
        only_a = elements_a - elements_b
        only_b = elements_b - elements_a

        overlap_ratio = len(common) / max(len(elements_a | elements_b), 1)

        return {
            "common_elements": list(common),
            "only_in_a": list(only_a),
            "only_in_b": list(only_b),
            "overlap_ratio": overlap_ratio,
            "claim_a_broader": len(claim_a.limitations) < len(claim_b.limitations),
        }

    def build_claim_tree(self, claims: List[ParsedClaim]) -> Dict[str, Any]:
        """Build a hierarchical claim tree for visualization."""
        tree: Dict[str, Any] = {"independent_claims": []}
        claims_dict = {c.claim_number: c for c in claims}

        for claim in claims:
            if claim.is_independent:
                node = self._build_tree_node(claim, claims_dict)
                tree["independent_claims"].append(node)

        return tree

    def _build_tree_node(
        self, claim: ParsedClaim, all_claims: Dict[int, ParsedClaim]
    ) -> Dict[str, Any]:
        """Recursively build a tree node for a claim and its dependents."""
        node = {
            "claim_number": claim.claim_number,
            "type": claim.claim_type,
            "preamble": claim.preamble,
            "limitation_count": claim.limitation_count,
            "scope_breadth": claim.scope_breadth,
            "is_method": claim.is_method_claim,
            "is_mpf": claim.is_means_plus_function,
            "dependents": [],
        }

        for dep_num in claim.dependent_claim_numbers:
            if dep_num in all_claims:
                child_node = self._build_tree_node(all_claims[dep_num], all_claims)
                node["dependents"].append(child_node)

        return node
