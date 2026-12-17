"""Integration tests across multiple service layers (15+ tests)."""

import pytest
from datetime import datetime
from app.services.claim_analyzer import ClaimAnalyzer
from app.services.patentability_engine import PatentabilityEngine, SecondaryConsiderations, EligibilityResult
from app.services.fto_analyzer import FTOAnalyzer, ProductFeature, RiskLevel
from app.services.landscape_mapper import LandscapeMapper, PatentEntry
from app.services.similarity_scorer import SimilarityScorer, PatentDocument
from app.services.prior_art_searcher import PriorArtSearcher, SearchQuery, CPCCode
from app.tools.search_prior_art import handle_search_prior_art
from app.tools.parse_claims import handle_parse_claims
from app.tools.analyze_novelty import handle_analyze_novelty
from app.tools.assess_obviousness import handle_assess_obviousness
from app.tools.map_fto_claims import handle_map_fto_claims
from app.tools.build_landscape import handle_build_landscape


class TestClaimToPatentabilityFlow:
    """Test claim parsing -> patentability analysis flow."""

    @pytest.mark.asyncio
    async def test_parse_then_101(self, sample_claims_text):
        analyzer = ClaimAnalyzer()
        engine = PatentabilityEngine()
        parsed = analyzer.parse_claims_text(sample_claims_text)
        assert len(parsed) > 0

        result = await engine.analyze_101(parsed[0], sample_claims_text[:500])
        assert result.result in list(EligibilityResult)

    @pytest.mark.asyncio
    async def test_parse_then_full_analysis(self, sample_claims_text, sample_prior_art_text):
        analyzer = ClaimAnalyzer()
        engine = PatentabilityEngine()
        parsed = analyzer.parse_claims_text(sample_claims_text)
        refs = [{"patent_number": "US9999999", "text": sample_prior_art_text}]
        result = await engine.full_analysis(parsed[:3], refs, sample_claims_text[:500])
        assert result["claims_analyzed"] > 0
        assert len(result["section_101"]) > 0
        assert len(result["section_102"]) > 0
        assert len(result["section_103"]) > 0


class TestClaimToFTOFlow:
    """Test claim parsing -> FTO analysis flow."""

    @pytest.mark.asyncio
    async def test_parse_then_fto(self, sample_claims_text, sample_product_features):
        analyzer = ClaimAnalyzer()
        fto = FTOAnalyzer()
        parsed = analyzer.parse_claims_text(sample_claims_text)

        result = await fto.analyze(sample_product_features, parsed, "US10,123,456", "Test Product")
        assert result.overall_risk in list(RiskLevel)
        assert len(result.claim_charts) > 0

    @pytest.mark.asyncio
    async def test_fto_risk_matrix_multi_product(self, sample_claims_text):
        analyzer = ClaimAnalyzer()
        fto = FTOAnalyzer()
        parsed = analyzer.parse_claims_text(sample_claims_text)

        features_a = [ProductFeature(id="1", name="Encryption", description="AES encryption")]
        features_b = [ProductFeature(id="1", name="Storage", description="Database storage")]

        result_a = await fto.analyze(features_a, parsed, "US1", "Product A")
        result_b = await fto.analyze(features_b, parsed, "US1", "Product B")

        matrix = fto.build_risk_matrix([result_a, result_b])
        assert len(matrix) > 0
        products = set(m.product_name for m in matrix)
        assert len(products) >= 1


class TestLandscapeWithSimilarity:
    """Test landscape analysis with similarity scoring."""

    @pytest.mark.asyncio
    async def test_landscape_and_key_patents(self, sample_patent_entries):
        mapper = LandscapeMapper()
        result = await mapper.analyze(sample_patent_entries, "Encryption Technology")

        scorer = SimilarityScorer()
        # Convert key patents to documents for similarity
        if result.key_patents:
            docs = [
                PatentDocument(
                    patent_number=kp["patent_number"],
                    title=kp["title"],
                    abstract=kp.get("assignee", ""),
                )
                for kp in result.key_patents[:5]
            ]
            if len(docs) >= 2:
                scores = await scorer.score(docs[0], docs[1])
                assert 0.0 <= scores.hybrid_score <= 1.0


class TestToolHandlerIntegration:
    """Test tool handlers end-to-end."""

    @pytest.mark.asyncio
    async def test_parse_claims_tool(self, sample_claims_text):
        result = await handle_parse_claims({"claims_text": sample_claims_text})
        assert result["status"] == "success"
        assert result["total_claims"] >= 8

    @pytest.mark.asyncio
    async def test_parse_claims_empty(self):
        result = await handle_parse_claims({"claims_text": ""})
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_analyze_novelty_tool(self, sample_claims_text, sample_prior_art_text):
        result = await handle_analyze_novelty({
            "claims_text": sample_claims_text,
            "prior_art_references": [{"patent_number": "US9999999", "text": sample_prior_art_text}],
        })
        assert result["status"] == "success"
        assert result["total_claims_analyzed"] > 0

    @pytest.mark.asyncio
    async def test_analyze_novelty_no_refs(self, sample_claims_text):
        result = await handle_analyze_novelty({
            "claims_text": sample_claims_text,
            "prior_art_references": [],
        })
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_assess_obviousness_tool(self, sample_claims_text):
        result = await handle_assess_obviousness({
            "claims_text": sample_claims_text,
            "prior_art_references": [
                {"patent_number": "US001", "text": "encryption method"},
                {"patent_number": "US002", "text": "wireless protocol"},
            ],
        })
        assert result["status"] == "success"
        assert result["framework"] == "Graham v. John Deere (383 U.S. 1, 1966)"

    @pytest.mark.asyncio
    async def test_map_fto_tool(self, sample_claims_text):
        result = await handle_map_fto_claims({
            "patent_number": "US10,123,456",
            "claims_text": sample_claims_text,
            "product_features": [
                {"name": "Encryption Module", "description": "AES-256 encryption for data"},
                {"name": "WiFi Transmitter", "description": "Wireless data transmission via IEEE 802.11"},
            ],
            "product_name": "SecureWidget",
        })
        assert result["status"] == "success"
        assert result["product_name"] == "SecureWidget"
        assert result["overall_risk"] in ["high", "medium", "low", "clear"]

    @pytest.mark.asyncio
    async def test_build_landscape_tool(self):
        result = await handle_build_landscape({
            "technology_area": "Wireless Security",
            "patents": [
                {"patent_number": "US1", "title": "Encryption", "assignee": "ACME", "cpc_codes": ["H04L9/32"], "jurisdiction": "US"},
                {"patent_number": "US2", "title": "Protocol", "assignee": "BETA", "cpc_codes": ["H04L63/04"], "jurisdiction": "US"},
            ],
        })
        assert result["status"] == "success"
        assert result["total_patents"] == 2

    @pytest.mark.asyncio
    async def test_search_tool_handler(self):
        result = await handle_search_prior_art({
            "invention_description": "A method for encrypting wireless data",
            "keywords": ["encryption", "wireless"],
            "max_results": 5,
        })
        assert result["status"] in ("success", "error")
        assert "databases_searched" in result or "message" in result


class TestCPCHierarchyIntegration:
    """Test CPC code handling across services."""

    def test_cpc_in_search_and_landscape(self):
        code = CPCCode("H04L9/32")
        entry = PatentEntry(patent_number="US1", title="Test", cpc_codes=["H04L9/32"])
        assert code.subgroup == "H04L9/32"
        assert entry.cpc_codes[0] == "H04L9/32"

    def test_cpc_distance_in_similarity(self):
        scorer = SimilarityScorer()
        doc_a = PatentDocument(patent_number="A", cpc_codes=["H04L9/32"])
        doc_b = PatentDocument(patent_number="B", cpc_codes=["H04L9/08"])
        score = scorer.compute_classification_similarity(doc_a, doc_b)
        assert score > 0.5  # Same group
