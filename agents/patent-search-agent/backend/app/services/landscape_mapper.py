"""Patent landscape and technology mapping service.

Generates technology landscapes: filing trends, assignee analysis,
white space identification, citation network analysis, and geographic
filing strategies from patent corpora.
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class PatentEntry:
    """Minimal patent data for landscape analysis."""
    patent_number: str
    title: str
    abstract: str = ""
    assignee: str = ""
    inventors: List[str] = field(default_factory=list)
    filing_date: Optional[datetime] = None
    publication_date: Optional[datetime] = None
    grant_date: Optional[datetime] = None
    cpc_codes: List[str] = field(default_factory=list)
    ipc_codes: List[str] = field(default_factory=list)
    jurisdiction: str = ""
    citations_forward: List[str] = field(default_factory=list)
    citations_backward: List[str] = field(default_factory=list)
    family_id: str = ""
    claims_count: int = 0
    is_granted: bool = False


@dataclass
class AssigneeProfile:
    """Profile of a patent assignee/filer."""
    name: str
    patent_count: int = 0
    earliest_filing: Optional[datetime] = None
    latest_filing: Optional[datetime] = None
    cpc_focus: List[str] = field(default_factory=list)
    jurisdictions: List[str] = field(default_factory=list)
    avg_citations_received: float = 0.0
    growth_rate: float = 0.0  # year-over-year patent filing growth


@dataclass
class WhiteSpace:
    """Identified technology white space (low patent density area)."""
    area_description: str
    cpc_codes: List[str] = field(default_factory=list)
    opportunity_score: float = 0.0  # 0.0 to 1.0
    nearby_technologies: List[str] = field(default_factory=list)
    potential_applications: List[str] = field(default_factory=list)
    rationale: str = ""


@dataclass
class CitationCluster:
    """A cluster of highly interconnected patents."""
    cluster_id: int
    central_patent: str
    patents: List[str] = field(default_factory=list)
    theme: str = ""
    total_citations: int = 0
    avg_citations: float = 0.0


@dataclass
class LandscapeResult:
    """Complete landscape analysis result."""
    technology_area: str
    total_patents: int = 0
    date_range: Tuple[Optional[datetime], Optional[datetime]] = (None, None)
    filing_trends: Dict[int, int] = field(default_factory=dict)  # year -> count
    top_assignees: List[AssigneeProfile] = field(default_factory=list)
    geographic_distribution: Dict[str, int] = field(default_factory=dict)  # jurisdiction -> count
    cpc_distribution: Dict[str, int] = field(default_factory=dict)  # CPC -> count
    white_spaces: List[WhiteSpace] = field(default_factory=list)
    citation_clusters: List[CitationCluster] = field(default_factory=list)
    key_patents: List[Dict[str, Any]] = field(default_factory=list)
    technology_evolution: Dict[str, Any] = field(default_factory=dict)
    competitive_positioning: Dict[str, Any] = field(default_factory=dict)


class LandscapeMapper:
    """Generates patent technology landscapes from a patent corpus."""

    def __init__(self, bedrock_client: Optional[Any] = None):
        self.bedrock_client = bedrock_client

    async def analyze(
        self, patents: List[PatentEntry], technology_area: str
    ) -> LandscapeResult:
        """Perform comprehensive landscape analysis."""
        result = LandscapeResult(
            technology_area=technology_area,
            total_patents=len(patents),
        )

        if not patents:
            return result

        # Date range
        dates = [p.filing_date for p in patents if p.filing_date]
        if dates:
            result.date_range = (min(dates), max(dates))

        # Parallel analyses
        result.filing_trends = self._analyze_filing_trends(patents)
        result.top_assignees = self._analyze_assignees(patents)
        result.geographic_distribution = self._analyze_geography(patents)
        result.cpc_distribution = self._analyze_cpc_distribution(patents)
        result.citation_clusters = self._analyze_citations(patents)
        result.key_patents = self._identify_key_patents(patents)
        result.white_spaces = self._identify_white_spaces(patents, technology_area)
        result.technology_evolution = self._analyze_evolution(patents)
        result.competitive_positioning = self._analyze_competitive_positioning(patents)

        return result

    # -------------------------------------------------------------------
    # Filing trends
    # -------------------------------------------------------------------
    def _analyze_filing_trends(self, patents: List[PatentEntry]) -> Dict[int, int]:
        """Analyze patent filing trends over time."""
        trends: Dict[int, int] = Counter()
        for patent in patents:
            if patent.filing_date:
                trends[patent.filing_date.year] += 1
        return dict(sorted(trends.items()))

    def get_trend_direction(self, trends: Dict[int, int], recent_years: int = 3) -> str:
        """Determine overall filing trend direction."""
        if len(trends) < 2:
            return "insufficient_data"

        years = sorted(trends.keys())
        if len(years) < recent_years:
            recent_years = len(years)

        recent = years[-recent_years:]
        earlier = years[:-recent_years] if len(years) > recent_years else years[:1]

        recent_avg = sum(trends[y] for y in recent) / len(recent)
        earlier_avg = sum(trends[y] for y in earlier) / max(len(earlier), 1)

        if recent_avg > earlier_avg * 1.2:
            return "increasing"
        elif recent_avg < earlier_avg * 0.8:
            return "decreasing"
        return "stable"

    # -------------------------------------------------------------------
    # Assignee analysis
    # -------------------------------------------------------------------
    def _analyze_assignees(self, patents: List[PatentEntry]) -> List[AssigneeProfile]:
        """Analyze top patent assignees/filers."""
        assignee_data: Dict[str, List[PatentEntry]] = defaultdict(list)
        for patent in patents:
            if patent.assignee:
                normalized = self._normalize_assignee_name(patent.assignee)
                assignee_data[normalized].append(patent)

        profiles: List[AssigneeProfile] = []
        for name, pats in assignee_data.items():
            filing_dates = [p.filing_date for p in pats if p.filing_date]
            all_cpc: List[str] = []
            for p in pats:
                all_cpc.extend(p.cpc_codes)
            cpc_counter = Counter(all_cpc)
            top_cpc = [code for code, _ in cpc_counter.most_common(5)]

            jurisdictions = list(set(p.jurisdiction for p in pats if p.jurisdiction))

            total_forward = sum(len(p.citations_forward) for p in pats)

            profile = AssigneeProfile(
                name=name,
                patent_count=len(pats),
                earliest_filing=min(filing_dates) if filing_dates else None,
                latest_filing=max(filing_dates) if filing_dates else None,
                cpc_focus=top_cpc,
                jurisdictions=jurisdictions,
                avg_citations_received=total_forward / max(len(pats), 1),
                growth_rate=self._calculate_growth_rate(pats),
            )
            profiles.append(profile)

        profiles.sort(key=lambda p: p.patent_count, reverse=True)
        return profiles[:20]

    def _normalize_assignee_name(self, name: str) -> str:
        """Normalize assignee names for deduplication."""
        name = name.strip().upper()
        # Remove common suffixes
        for suffix in [" INC", " INC.", " LLC", " LTD", " LTD.", " CORP", " CORP.", " CO.", " GMBH", " S.A.", " AG"]:
            if name.endswith(suffix):
                name = name[: -len(suffix)]
        return name.strip()

    def _calculate_growth_rate(self, patents: List[PatentEntry]) -> float:
        """Calculate year-over-year filing growth rate."""
        yearly: Dict[int, int] = Counter()
        for p in patents:
            if p.filing_date:
                yearly[p.filing_date.year] += 1
        if len(yearly) < 2:
            return 0.0

        years = sorted(yearly.keys())
        if len(years) < 2:
            return 0.0

        recent = yearly[years[-1]]
        previous = yearly[years[-2]]
        if previous == 0:
            return 1.0 if recent > 0 else 0.0
        return (recent - previous) / previous

    # -------------------------------------------------------------------
    # Geographic analysis
    # -------------------------------------------------------------------
    def _analyze_geography(self, patents: List[PatentEntry]) -> Dict[str, int]:
        """Analyze geographic filing distribution."""
        geo: Dict[str, int] = Counter()
        for patent in patents:
            if patent.jurisdiction:
                geo[patent.jurisdiction.upper()] += 1
        return dict(geo.most_common(20))

    def get_filing_strategy_type(self, geo: Dict[str, int]) -> str:
        """Classify the filing strategy type."""
        if not geo:
            return "unknown"
        total = sum(geo.values())
        top_jurisdiction_share = max(geo.values()) / max(total, 1)
        jurisdiction_count = len(geo)

        if jurisdiction_count >= 5 and top_jurisdiction_share < 0.5:
            return "global"
        elif jurisdiction_count >= 3:
            return "regional"
        elif jurisdiction_count == 2:
            return "bilateral"
        return "domestic"

    # -------------------------------------------------------------------
    # CPC distribution
    # -------------------------------------------------------------------
    def _analyze_cpc_distribution(self, patents: List[PatentEntry]) -> Dict[str, int]:
        """Analyze CPC classification distribution."""
        cpc_counter: Dict[str, int] = Counter()
        for patent in patents:
            for code in patent.cpc_codes:
                # Count at subclass level (e.g. "H04L")
                if len(code) >= 4:
                    cpc_counter[code[:4]] += 1
                elif len(code) >= 3:
                    cpc_counter[code[:3]] += 1
        return dict(cpc_counter.most_common(30))

    def get_technology_focus(self, cpc_dist: Dict[str, int]) -> List[Dict[str, Any]]:
        """Identify main technology focus areas from CPC distribution."""
        if not cpc_dist:
            return []

        total = sum(cpc_dist.values())
        focus_areas: List[Dict[str, Any]] = []
        for code, count in sorted(cpc_dist.items(), key=lambda x: x[1], reverse=True)[:5]:
            focus_areas.append({
                "cpc_code": code,
                "count": count,
                "share": count / max(total, 1),
                "description": self._get_cpc_description(code),
            })
        return focus_areas

    def _get_cpc_description(self, code: str) -> str:
        """Get human-readable CPC code description."""
        # Simplified CPC section descriptions
        section_map = {
            "A": "Human Necessities",
            "B": "Performing Operations; Transporting",
            "C": "Chemistry; Metallurgy",
            "D": "Textiles; Paper",
            "E": "Fixed Constructions",
            "F": "Mechanical Engineering; Lighting; Heating; Weapons; Blasting",
            "G": "Physics",
            "H": "Electricity",
            "Y": "General Tagging of Cross-Sectional Technologies",
        }
        if code and code[0] in section_map:
            return f"{section_map[code[0]]} ({code})"
        return code

    # -------------------------------------------------------------------
    # White space identification
    # -------------------------------------------------------------------
    def _identify_white_spaces(
        self, patents: List[PatentEntry], technology_area: str
    ) -> List[WhiteSpace]:
        """Identify technology areas with low patent density (opportunities)."""
        white_spaces: List[WhiteSpace] = []

        # Analyze CPC coverage gaps
        all_cpc = Counter()
        for p in patents:
            for code in p.cpc_codes:
                if len(code) >= 4:
                    all_cpc[code[:4]] += 1

        if not all_cpc:
            return white_spaces

        # Find CPC subclasses within the same section that have low filing activity
        sections = set(code[0] for code in all_cpc.keys())
        avg_filings = sum(all_cpc.values()) / max(len(all_cpc), 1)

        for code, count in all_cpc.items():
            if count < avg_filings * 0.3:  # Below 30% of average
                opportunity_score = 1.0 - (count / max(avg_filings, 1))
                nearby = [c for c in all_cpc.keys() if c[:3] == code[:3] and c != code]

                ws = WhiteSpace(
                    area_description=f"Low-density area in {self._get_cpc_description(code)}",
                    cpc_codes=[code],
                    opportunity_score=min(1.0, opportunity_score),
                    nearby_technologies=nearby[:5],
                    rationale=f"Only {count} filing(s) vs average of {avg_filings:.1f}",
                )
                white_spaces.append(ws)

        # Sort by opportunity score
        white_spaces.sort(key=lambda w: w.opportunity_score, reverse=True)
        return white_spaces[:10]

    # -------------------------------------------------------------------
    # Citation analysis
    # -------------------------------------------------------------------
    def _analyze_citations(self, patents: List[PatentEntry]) -> List[CitationCluster]:
        """Identify citation clusters (groups of highly interconnected patents)."""
        clusters: List[CitationCluster] = []
        patent_map = {p.patent_number: p for p in patents}

        # Build citation graph
        citation_count: Dict[str, int] = Counter()
        for patent in patents:
            for cited in patent.citations_forward:
                citation_count[cited] += 1
            for citing in patent.citations_backward:
                citation_count[patent.patent_number] += 0  # Ensure entry exists

        # Find most-cited patents as cluster centers
        most_cited = citation_count.most_common(10)
        for cluster_id, (patent_num, cite_count) in enumerate(most_cited):
            if cite_count < 2:
                continue

            # Find connected patents
            connected = set()
            if patent_num in patent_map:
                connected.update(patent_map[patent_num].citations_forward[:10])
                connected.update(patent_map[patent_num].citations_backward[:10])

            cluster = CitationCluster(
                cluster_id=cluster_id,
                central_patent=patent_num,
                patents=list(connected)[:20],
                total_citations=cite_count,
                avg_citations=cite_count / max(len(connected), 1),
            )
            clusters.append(cluster)

        return clusters

    # -------------------------------------------------------------------
    # Key patents
    # -------------------------------------------------------------------
    def _identify_key_patents(self, patents: List[PatentEntry]) -> List[Dict[str, Any]]:
        """Identify the most influential patents in the landscape."""
        scored: List[Tuple[float, PatentEntry]] = []

        for patent in patents:
            score = 0.0
            # Forward citations (most important signal)
            score += len(patent.citations_forward) * 2.0
            # Backward citations (indicates awareness)
            score += len(patent.citations_backward) * 0.5
            # Early filing date (pioneer patents)
            if patent.filing_date:
                years_old = (datetime.utcnow() - patent.filing_date).days / 365.25
                if years_old > 10:
                    score += 1.0
            scored.append((score, patent))

        scored.sort(key=lambda x: x[0], reverse=True)

        key_patents: List[Dict[str, Any]] = []
        for score, patent in scored[:15]:
            key_patents.append({
                "patent_number": patent.patent_number,
                "title": patent.title,
                "assignee": patent.assignee,
                "filing_date": patent.filing_date.isoformat() if patent.filing_date else None,
                "influence_score": round(score, 2),
                "forward_citations": len(patent.citations_forward),
                "backward_citations": len(patent.citations_backward),
            })

        return key_patents

    # -------------------------------------------------------------------
    # Technology evolution
    # -------------------------------------------------------------------
    def _analyze_evolution(self, patents: List[PatentEntry]) -> Dict[str, Any]:
        """Analyze how technology focus has evolved over time."""
        era_cpc: Dict[str, Counter] = defaultdict(Counter)

        for patent in patents:
            if not patent.filing_date:
                continue
            year = patent.filing_date.year
            # Group into 3-year eras
            era = f"{(year // 3) * 3}-{(year // 3) * 3 + 2}"
            for code in patent.cpc_codes:
                if len(code) >= 4:
                    era_cpc[era][code[:4]] += 1

        evolution: Dict[str, Any] = {}
        for era in sorted(era_cpc.keys()):
            top_5 = era_cpc[era].most_common(5)
            evolution[era] = [{"cpc": code, "count": count} for code, count in top_5]

        return {"eras": evolution, "era_count": len(evolution)}

    # -------------------------------------------------------------------
    # Competitive positioning
    # -------------------------------------------------------------------
    def _analyze_competitive_positioning(self, patents: List[PatentEntry]) -> Dict[str, Any]:
        """Analyze competitive positioning of top assignees."""
        assignee_data: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "cpc_focus": Counter(), "citations": 0, "jurisdictions": set()}
        )

        for patent in patents:
            if not patent.assignee:
                continue
            name = self._normalize_assignee_name(patent.assignee)
            data = assignee_data[name]
            data["count"] += 1
            data["citations"] += len(patent.citations_forward)
            for code in patent.cpc_codes:
                if len(code) >= 4:
                    data["cpc_focus"][code[:4]] += 1
            if patent.jurisdiction:
                data["jurisdictions"].add(patent.jurisdiction)

        positioning: Dict[str, Any] = {"players": []}
        for name, data in sorted(assignee_data.items(), key=lambda x: x[1]["count"], reverse=True)[:10]:
            top_cpc = [c for c, _ in data["cpc_focus"].most_common(3)]
            positioning["players"].append({
                "name": name,
                "portfolio_size": data["count"],
                "total_citations": data["citations"],
                "citation_intensity": data["citations"] / max(data["count"], 1),
                "focus_areas": top_cpc,
                "geographic_reach": len(data["jurisdictions"]),
            })

        return positioning
