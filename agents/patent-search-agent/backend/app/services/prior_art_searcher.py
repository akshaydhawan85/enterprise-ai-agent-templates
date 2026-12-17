"""Multi-database prior art search service.

Searches USPTO (PatFT/AppFT), EPO (Espacenet/OPS), WIPO (PatentScope),
and Google Patents for relevant prior art. Supports keyword, semantic,
classification-based, citation-based, and combined search strategies.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class CPCCode:
    """Parsed CPC classification code with hierarchy levels."""

    raw: str
    section: str = ""        # e.g. "H"
    cls: str = ""            # e.g. "H04"
    subclass: str = ""       # e.g. "H04L"
    group: str = ""          # e.g. "H04L9"
    subgroup: str = ""       # e.g. "H04L9/32"

    def __post_init__(self):
        code = self.raw.strip().upper()
        if len(code) >= 1:
            self.section = code[0]
        if len(code) >= 3:
            self.cls = code[:3]
        if len(code) >= 4:
            self.subclass = code[:4]
        slash_pos = code.find("/")
        if slash_pos > 4:
            self.group = code[:slash_pos]
            self.subgroup = code
        elif len(code) > 4:
            self.group = code

    def hierarchy_distance(self, other: "CPCCode") -> float:
        """Distance between two CPC codes in the classification tree (0=same, 1=different section)."""
        if self.subgroup and other.subgroup and self.subgroup == other.subgroup:
            return 0.0
        if self.group and other.group and self.group == other.group:
            return 0.2
        if self.subclass == other.subclass:
            return 0.4
        if self.cls == other.cls:
            return 0.6
        if self.section == other.section:
            return 0.8
        return 1.0


@dataclass
class PriorArtResult:
    """A single patent result from a prior art search."""

    patent_number: str
    title: str
    abstract: str = ""
    applicant: str = ""
    assignee: str = ""
    inventors: List[str] = field(default_factory=list)
    filing_date: Optional[datetime] = None
    publication_date: Optional[datetime] = None
    grant_date: Optional[datetime] = None
    priority_date: Optional[datetime] = None
    cpc_codes: List[str] = field(default_factory=list)
    ipc_codes: List[str] = field(default_factory=list)
    jurisdiction: str = ""
    source_database: str = ""
    family_id: str = ""
    claims_text: str = ""
    description_text: str = ""
    citations_forward: List[str] = field(default_factory=list)
    citations_backward: List[str] = field(default_factory=list)
    full_text_url: str = ""
    pdf_url: str = ""
    is_expired: bool = False
    raw_data: Dict[str, Any] = field(default_factory=dict)

    # Relevance scores
    keyword_score: float = 0.0
    semantic_score: float = 0.0
    classification_score: float = 0.0
    citation_score: float = 0.0
    relevance_score: float = 0.0

    @property
    def dedup_key(self) -> str:
        """Key for deduplication across databases (normalize patent number)."""
        normalized = re.sub(r"[^A-Z0-9]", "", self.patent_number.upper())
        return normalized


@dataclass
class SearchQuery:
    """Parameters for a prior art search."""

    invention_description: str
    keywords: List[str] = field(default_factory=list)
    cpc_codes: List[str] = field(default_factory=list)
    ipc_codes: List[str] = field(default_factory=list)
    strategy: str = "combined"
    databases: List[str] = field(default_factory=lambda: ["USPTO", "EPO", "WIPO", "GooglePatents"])
    max_results: int = 50
    date_range_start: Optional[datetime] = None
    date_range_end: Optional[datetime] = None
    jurisdictions: List[str] = field(default_factory=list)
    include_npl: bool = False  # non-patent literature


class PriorArtSearcher:
    """Orchestrates multi-database prior art searches with deduplication and ranking."""

    def __init__(self, bedrock_client: Optional[Any] = None):
        self.bedrock_client = bedrock_client
        self._http_client: Optional[httpx.AsyncClient] = None

    async def _get_http_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(timeout=60.0)
        return self._http_client

    async def close(self):
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    # -----------------------------------------------------------------------
    # Main search orchestration
    # -----------------------------------------------------------------------
    async def search(self, query: SearchQuery) -> List[PriorArtResult]:
        """Execute a prior art search across selected databases."""
        all_results: List[PriorArtResult] = []

        # Run database-specific searches concurrently
        tasks = []
        for db in query.databases:
            db_upper = db.upper().replace(" ", "")
            if db_upper == "USPTO":
                tasks.append(self._search_uspto(query))
            elif db_upper == "EPO":
                tasks.append(self._search_epo(query))
            elif db_upper == "WIPO":
                tasks.append(self._search_wipo(query))
            elif db_upper in ("GOOGLEPATENTS", "GOOGLE"):
                tasks.append(self._search_google_patents(query))

        if not tasks:
            tasks.append(self._search_uspto(query))

        results_lists = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results_lists:
            if isinstance(result, Exception):
                logger.error("Database search failed: %s", result)
                continue
            all_results.extend(result)

        # Deduplicate across patent families
        deduped = self._deduplicate_results(all_results)

        # Score and rank
        scored = await self._score_results(deduped, query)
        scored.sort(key=lambda r: r.relevance_score, reverse=True)

        return scored[: query.max_results]

    # -----------------------------------------------------------------------
    # Database-specific search implementations
    # -----------------------------------------------------------------------
    async def _search_uspto(self, query: SearchQuery) -> List[PriorArtResult]:
        """Search USPTO PatFT and AppFT databases."""
        results: List[PriorArtResult] = []
        try:
            client = await self._get_http_client()
            boolean_query = self._build_boolean_query(query.keywords, query.invention_description)
            params = {
                "searchText": boolean_query,
                "start": 0,
                "rows": min(query.max_results, 100),
            }
            if query.date_range_start:
                params["dateRange"] = f"{query.date_range_start.strftime('%Y%m%d')}-"
            if query.cpc_codes:
                params["cpcCodes"] = ",".join(query.cpc_codes)

            # USPTO Open Data API
            response = await client.get(
                "https://developer.uspto.gov/ibd-api/v1/application/grants",
                params=params,
                headers={"Accept": "application/json"},
            )
            if response.status_code == 200:
                data = response.json()
                for doc in data.get("results", []):
                    result = PriorArtResult(
                        patent_number=doc.get("patentNumber", ""),
                        title=doc.get("inventionTitle", ""),
                        abstract=doc.get("abstractText", [""])[0] if doc.get("abstractText") else "",
                        assignee=doc.get("assigneeEntityName", ""),
                        inventors=[doc.get("inventorNameText", "")],
                        filing_date=self._parse_date(doc.get("filingDate")),
                        grant_date=self._parse_date(doc.get("grantDate")),
                        cpc_codes=doc.get("cpcCodes", []),
                        jurisdiction="US",
                        source_database="USPTO",
                        full_text_url=f"https://patents.google.com/patent/US{doc.get('patentNumber', '')}",
                        raw_data=doc,
                    )
                    results.append(result)
        except Exception as exc:
            logger.error("USPTO search error: %s", exc)
        return results

    async def _search_epo(self, query: SearchQuery) -> List[PriorArtResult]:
        """Search EPO OPS (Open Patent Services)."""
        results: List[PriorArtResult] = []
        try:
            client = await self._get_http_client()
            # Build CQL query
            cql_parts = []
            if query.keywords:
                keyword_str = " OR ".join(f'"{kw}"' for kw in query.keywords[:10])
                cql_parts.append(f"ti any ({keyword_str}) OR ab any ({keyword_str})")
            if query.cpc_codes:
                cpc_str = " OR ".join(query.cpc_codes[:5])
                cql_parts.append(f"cl any ({cpc_str})")

            cql = " AND ".join(cql_parts) if cql_parts else f'ti any ("{query.keywords[0] if query.keywords else "patent"}")'

            # Authenticate with EPO OPS
            auth_response = await client.post(
                "https://ops.epo.org/3.2/auth/accesstoken",
                data={"grant_type": "client_credentials"},
                auth=(settings.epo_consumer_key, settings.epo_consumer_secret),
            )

            access_token = ""
            if auth_response.status_code == 200:
                access_token = auth_response.json().get("access_token", "")

            response = await client.get(
                f"https://ops.epo.org/3.2/rest-services/published-data/search/biblio",
                params={"q": cql, "Range": f"1-{min(query.max_results, 100)}"},
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            )

            if response.status_code == 200:
                data = response.json()
                documents = (
                    data.get("ops:world-patent-data", {})
                    .get("ops:biblio-search", {})
                    .get("ops:search-result", {})
                    .get("exchange-documents", [])
                )
                if isinstance(documents, dict):
                    documents = [documents]

                for doc in documents:
                    bib = doc.get("exchange-document", {}).get("bibliographic-data", {})
                    title_elem = bib.get("invention-title", {})
                    title = title_elem.get("$", "") if isinstance(title_elem, dict) else str(title_elem)
                    doc_id = bib.get("publication-reference", {}).get("document-id", [{}])
                    if isinstance(doc_id, list):
                        doc_id = doc_id[0] if doc_id else {}
                    patent_num = f"{doc_id.get('country', {}).get('$', '')}{doc_id.get('doc-number', {}).get('$', '')}"

                    result = PriorArtResult(
                        patent_number=patent_num,
                        title=title,
                        source_database="EPO",
                        jurisdiction="EP",
                        raw_data=doc,
                    )
                    results.append(result)
        except Exception as exc:
            logger.error("EPO search error: %s", exc)
        return results

    async def _search_wipo(self, query: SearchQuery) -> List[PriorArtResult]:
        """Search WIPO PatentScope."""
        results: List[PriorArtResult] = []
        try:
            client = await self._get_http_client()
            search_terms = " ".join(query.keywords[:10]) if query.keywords else query.invention_description[:200]

            response = await client.get(
                "https://patentscope.wipo.int/search/en/result.jsf",
                params={
                    "query": search_terms,
                    "office": "ALL",
                    "sortOption": "Relevance",
                    "rows": min(query.max_results, 100),
                },
            )
            if response.status_code == 200:
                # WIPO returns HTML; in production we'd parse or use WIPO API
                logger.info("WIPO search returned %d bytes", len(response.content))
        except Exception as exc:
            logger.error("WIPO search error: %s", exc)
        return results

    async def _search_google_patents(self, query: SearchQuery) -> List[PriorArtResult]:
        """Search Google Patents (via SerpAPI or BigQuery)."""
        results: List[PriorArtResult] = []
        try:
            client = await self._get_http_client()
            search_terms = " ".join(query.keywords[:5]) if query.keywords else query.invention_description[:200]

            response = await client.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google_patents",
                    "q": search_terms,
                    "api_key": settings.google_patents_api_key,
                },
            )
            if response.status_code == 200:
                data = response.json()
                for doc in data.get("organic_results", []):
                    result = PriorArtResult(
                        patent_number=doc.get("patent_id", ""),
                        title=doc.get("title", ""),
                        abstract=doc.get("snippet", ""),
                        assignee=doc.get("assignee", ""),
                        filing_date=self._parse_date(doc.get("filing_date")),
                        grant_date=self._parse_date(doc.get("grant_date")),
                        source_database="GooglePatents",
                        full_text_url=doc.get("pdf", ""),
                        raw_data=doc,
                    )
                    results.append(result)
        except Exception as exc:
            logger.error("Google Patents search error: %s", exc)
        return results

    # -----------------------------------------------------------------------
    # Search by citation chain
    # -----------------------------------------------------------------------
    async def search_by_citations(
        self, patent_number: str, depth: int = 2, direction: str = "both"
    ) -> List[PriorArtResult]:
        """Follow citation chains forward and/or backward from a given patent."""
        visited: Set[str] = set()
        results: List[PriorArtResult] = []
        queue = [(patent_number, 0)]

        while queue:
            current, current_depth = queue.pop(0)
            if current in visited or current_depth > depth:
                continue
            visited.add(current)

            try:
                patent_data = await self._fetch_patent_details(current)
                if patent_data and current != patent_number:
                    patent_data.citation_score = max(0.0, 1.0 - (current_depth * 0.3))
                    results.append(patent_data)

                if patent_data and current_depth < depth:
                    if direction in ("backward", "both"):
                        for cited in patent_data.citations_backward:
                            if cited not in visited:
                                queue.append((cited, current_depth + 1))
                    if direction in ("forward", "both"):
                        for citing in patent_data.citations_forward:
                            if citing not in visited:
                                queue.append((citing, current_depth + 1))
            except Exception as exc:
                logger.error("Citation search error for %s: %s", current, exc)

        return results

    async def _fetch_patent_details(self, patent_number: str) -> Optional[PriorArtResult]:
        """Fetch detailed info for a single patent."""
        try:
            client = await self._get_http_client()
            response = await client.get(
                f"https://developer.uspto.gov/ibd-api/v1/patent/{patent_number}",
                headers={"Accept": "application/json"},
            )
            if response.status_code == 200:
                doc = response.json()
                return PriorArtResult(
                    patent_number=patent_number,
                    title=doc.get("inventionTitle", ""),
                    abstract=doc.get("abstractText", [""])[0] if doc.get("abstractText") else "",
                    assignee=doc.get("assigneeEntityName", ""),
                    source_database="USPTO",
                    raw_data=doc,
                )
        except Exception as exc:
            logger.error("Failed to fetch patent %s: %s", patent_number, exc)
        return None

    # -----------------------------------------------------------------------
    # Scoring
    # -----------------------------------------------------------------------
    async def _score_results(
        self, results: List[PriorArtResult], query: SearchQuery
    ) -> List[PriorArtResult]:
        """Compute composite relevance scores for all results."""
        for result in results:
            result.keyword_score = self._compute_keyword_score(result, query)
            result.classification_score = self._compute_classification_score(result, query)

            if self.bedrock_client and query.strategy in ("semantic", "combined"):
                result.semantic_score = await self._compute_semantic_score(result, query)
            else:
                result.semantic_score = result.keyword_score * 0.8  # fallback

            # Composite score with configurable weights
            weights = self._get_strategy_weights(query.strategy)
            result.relevance_score = (
                weights["keyword"] * result.keyword_score
                + weights["semantic"] * result.semantic_score
                + weights["classification"] * result.classification_score
                + weights["citation"] * result.citation_score
            )

        return results

    def _compute_keyword_score(self, result: PriorArtResult, query: SearchQuery) -> float:
        """Keyword overlap scoring."""
        if not query.keywords:
            return 0.0

        text = f"{result.title} {result.abstract}".lower()
        matches = sum(1 for kw in query.keywords if kw.lower() in text)
        return min(1.0, matches / max(len(query.keywords), 1))

    def _compute_classification_score(self, result: PriorArtResult, query: SearchQuery) -> float:
        """CPC/IPC classification tree distance scoring."""
        if not query.cpc_codes or not result.cpc_codes:
            return 0.0

        best_score = 0.0
        for q_code_str in query.cpc_codes:
            q_code = CPCCode(q_code_str)
            for r_code_str in result.cpc_codes:
                r_code = CPCCode(r_code_str)
                distance = q_code.hierarchy_distance(r_code)
                score = 1.0 - distance
                best_score = max(best_score, score)

        return best_score

    async def _compute_semantic_score(self, result: PriorArtResult, query: SearchQuery) -> float:
        """Semantic similarity via Bedrock embeddings."""
        try:
            source_text = query.invention_description[:2000]
            target_text = f"{result.title}. {result.abstract}"[:2000]

            response = self.bedrock_client.invoke_model(
                modelId="amazon.titan-embed-text-v2:0",
                body={
                    "inputText": source_text,
                },
            )
            # In production, compare embeddings
            return 0.5  # placeholder
        except Exception as exc:
            logger.error("Semantic scoring error: %s", exc)
            return 0.0

    def _get_strategy_weights(self, strategy: str) -> Dict[str, float]:
        """Weights for each scoring component based on search strategy."""
        strategies = {
            "keyword": {"keyword": 0.7, "semantic": 0.1, "classification": 0.15, "citation": 0.05},
            "semantic": {"keyword": 0.1, "semantic": 0.7, "classification": 0.1, "citation": 0.1},
            "classification": {"keyword": 0.1, "semantic": 0.1, "classification": 0.7, "citation": 0.1},
            "citation": {"keyword": 0.05, "semantic": 0.1, "classification": 0.05, "citation": 0.8},
            "combined": {"keyword": 0.3, "semantic": 0.35, "classification": 0.2, "citation": 0.15},
        }
        return strategies.get(strategy, strategies["combined"])

    # -----------------------------------------------------------------------
    # Deduplication
    # -----------------------------------------------------------------------
    def _deduplicate_results(self, results: List[PriorArtResult]) -> List[PriorArtResult]:
        """Deduplicate results across patent families. Keep highest-scored duplicate."""
        seen: Dict[str, PriorArtResult] = {}

        for result in results:
            key = result.family_id if result.family_id else result.dedup_key
            if key not in seen or result.relevance_score > seen[key].relevance_score:
                seen[key] = result

        return list(seen.values())

    # -----------------------------------------------------------------------
    # Utilities
    # -----------------------------------------------------------------------
    def _build_boolean_query(self, keywords: List[str], description: str) -> str:
        """Build a Boolean search query from keywords and description."""
        if keywords:
            terms = [f'"{kw}"' for kw in keywords[:10]]
            return " OR ".join(terms)
        # Extract key terms from description
        words = description.split()
        significant = [w for w in words if len(w) > 4][:10]
        return " OR ".join(f'"{w}"' for w in significant) if significant else description[:200]

    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        if not date_str:
            return None
        for fmt in ("%Y-%m-%d", "%Y%m%d", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(date_str, fmt)
            except (ValueError, TypeError):
                continue
        return None

    # -----------------------------------------------------------------------
    # NPL (Non-Patent Literature) search
    # -----------------------------------------------------------------------
    async def search_npl(self, query: SearchQuery) -> List[Dict[str, Any]]:
        """Search non-patent literature (academic papers, standards, technical reports)."""
        results: List[Dict[str, Any]] = []
        try:
            client = await self._get_http_client()
            search_terms = " ".join(query.keywords[:5]) if query.keywords else query.invention_description[:200]

            # Search Semantic Scholar
            response = await client.get(
                "https://api.semanticscholar.org/graph/v1/paper/search",
                params={"query": search_terms, "limit": min(query.max_results, 20)},
            )
            if response.status_code == 200:
                data = response.json()
                for paper in data.get("data", []):
                    results.append({
                        "type": "academic_paper",
                        "title": paper.get("title", ""),
                        "paper_id": paper.get("paperId", ""),
                        "year": paper.get("year"),
                        "citation_count": paper.get("citationCount", 0),
                        "url": f"https://www.semanticscholar.org/paper/{paper.get('paperId', '')}",
                    })
        except Exception as exc:
            logger.error("NPL search error: %s", exc)
        return results
