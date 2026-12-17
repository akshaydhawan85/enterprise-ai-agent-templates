"""Tests for privilege_detector.py -- 28 tests."""

import uuid
import pytest

from app.services.privilege_detector import PrivilegeConfig, PrivilegeDetector, PrivilegeResult


@pytest.fixture
def detector():
    config = PrivilegeConfig(
        attorney_domains=["lawfirm.com", "counsel.com"],
        attorney_names=["Jane Doe", "Sarah Legal"],
        law_firm_names=["Smith & Associates LLP"],
        client_domains=["acmecorp.com"],
    )
    return PrivilegeDetector(config=config)


class TestPrivilegeConfig:
    def test_default_keywords(self):
        c = PrivilegeConfig()
        assert "attorney-client" in c.privilege_keywords
        assert "litigation strategy" in c.work_product_keywords

    def test_custom_attorney_domains(self):
        c = PrivilegeConfig(attorney_domains=["legal.co"])
        assert "legal.co" in c.attorney_domains

    def test_waiver_indicators_present(self):
        c = PrivilegeConfig()
        assert "forwarded to" in c.waiver_indicators


class TestPrivilegeDetector:
    @pytest.mark.asyncio
    async def test_empty_document(self, detector, document_id):
        result = await detector.analyze_document(document_id, "")
        assert result.privilege_code == "not_privileged"
        assert result.confidence > 0.9

    @pytest.mark.asyncio
    async def test_non_privileged_document(self, detector, document_id):
        result = await detector.analyze_document(document_id, "Regular business meeting notes about Q3 planning.")
        assert result.privilege_code == "not_privileged"

    @pytest.mark.asyncio
    async def test_privilege_keywords_detected(self, detector, document_id, privileged_email):
        result = await detector.analyze_document(document_id, privileged_email, {"from": "general.counsel@acmecorp.com", "to": ["ceo@acmecorp.com"]})
        assert result.privilege_code in ("attorney_client", "work_product")

    @pytest.mark.asyncio
    async def test_attorney_domain_detection(self, detector, document_id):
        meta = {"from": "lawyer@lawfirm.com", "to": ["client@acmecorp.com"]}
        result = await detector.analyze_document(document_id, "Please find my legal advice below.", meta)
        indicators = [i for i in result.indicators if i.get("type") == "attorney_domain"]
        assert len(indicators) > 0

    @pytest.mark.asyncio
    async def test_attorney_name_detection(self, detector, document_id):
        meta = {"from": "Jane Doe <jane@lawfirm.com>", "to": ["client@acmecorp.com"]}
        result = await detector.analyze_document(document_id, "Legal advice regarding the matter.", meta)
        assert any(i.get("type") == "attorney_name" for i in result.indicators)

    @pytest.mark.asyncio
    async def test_law_firm_detection(self, detector, document_id):
        meta = {"from": "partner@smithassociates.com", "to": ["ceo@acmecorp.com"], "cc": ["Smith & Associates LLP"]}
        result = await detector.analyze_document(document_id, "Regarding our representation.", meta)
        assert any(i.get("type") == "law_firm" for i in result.indicators)

    def test_check_attorney_involvement_esq(self, detector):
        indicators = detector._check_attorney_involvement("Meeting with John Smith, Esq. regarding the case.", None)
        assert any(i.get("type") == "attorney_term" for i in indicators)

    def test_check_attorney_involvement_general_counsel(self, detector):
        indicators = detector._check_attorney_involvement("The General Counsel advised against proceeding.", None)
        assert len(indicators) > 0

    def test_check_privilege_keywords_found(self, detector):
        text = "This communication is privileged and confidential. Attorney-client privilege applies."
        indicators = detector._check_privilege_keywords(text)
        assert len(indicators) >= 2

    def test_check_privilege_keywords_none(self, detector):
        indicators = detector._check_privilege_keywords("Regular meeting about product roadmap.")
        assert len(indicators) == 0

    def test_check_work_product_found(self, detector):
        text = "This litigation strategy memo outlines our case theory and trial preparation."
        indicators = detector._check_work_product(text)
        assert len(indicators) >= 2

    def test_check_work_product_none(self, detector):
        indicators = detector._check_work_product("Sales report for Q3 2024.")
        assert len(indicators) == 0

    def test_check_waiver_risks_forwarded(self, detector):
        text = "As forwarded to the entire team."
        risks = detector._check_waiver_risks(text, None)
        assert len(risks) > 0

    def test_check_waiver_third_party(self, detector):
        meta = {"to": ["external@thirdparty.com"]}
        risks = detector._check_waiver_risks("Content", meta)
        assert any(r.get("type") == "third_party_recipient" for r in risks)

    def test_check_waiver_no_risk(self, detector):
        meta = {"to": ["colleague@acmecorp.com"]}
        risks = detector._check_waiver_risks("Internal discussion only.", meta)
        third_party = [r for r in risks if r.get("type") == "third_party_recipient"]
        assert len(third_party) == 0

    def test_rule_based_attorney_client(self, detector, document_id):
        attorney = [{"type": "attorney_domain", "value": "a@lawfirm.com", "weight": 0.7}]
        keyword = [{"type": "privilege_keyword", "keyword": "privileged", "weight": 0.6}]
        result = detector._rule_based_determination(document_id, attorney, keyword, [], [])
        assert result.privilege_code == "attorney_client"

    def test_rule_based_work_product(self, detector, document_id):
        attorney = [{"type": "attorney_term", "weight": 0.5}]
        wp = [{"type": "work_product", "keyword": "litigation strategy", "weight": 0.65}]
        result = detector._rule_based_determination(document_id, attorney, [], wp, [])
        assert result.privilege_code == "work_product"

    def test_rule_based_no_indicators(self, detector, document_id):
        result = detector._rule_based_determination(document_id, [], [], [], [])
        assert result.privilege_code == "not_privileged"

    def test_clawback_eligible(self, detector):
        pr = PrivilegeResult(document_id=uuid.uuid4(), privilege_code="attorney_client", confidence=0.85)
        result = detector.check_clawback_eligibility(pr)
        assert result["eligible"] is True

    def test_clawback_not_eligible_low_confidence(self, detector):
        pr = PrivilegeResult(document_id=uuid.uuid4(), privilege_code="attorney_client", confidence=0.3)
        result = detector.check_clawback_eligibility(pr)
        assert result["eligible"] is False

    def test_clawback_not_privileged(self, detector):
        pr = PrivilegeResult(document_id=uuid.uuid4(), privilege_code="not_privileged", confidence=0.9)
        result = detector.check_clawback_eligibility(pr)
        assert result["eligible"] is False

    def test_clawback_high_waiver_risk(self, detector):
        pr = PrivilegeResult(
            document_id=uuid.uuid4(), privilege_code="attorney_client", confidence=0.85,
            waiver_risks=[{"severity": "high", "type": "third_party"}]
        )
        result = detector.check_clawback_eligibility(pr)
        assert result["eligible"] is False

    def test_generate_privilege_log_entry(self, detector, document_id):
        meta = {"from": "lawyer@lawfirm.com", "to": ["ceo@acmecorp.com"], "subject": "Legal Advice", "date": "2024-01-15"}
        pr = PrivilegeResult(document_id=document_id, privilege_code="attorney_client", confidence=0.9)
        entry = detector.generate_privilege_log_entry(document_id, "Privileged content.", meta, pr)
        assert entry["doc_from"] == "lawyer@lawfirm.com"
        assert entry["privilege_basis"] == ["attorney_client"]
        assert "Withheld" in entry["description"]

    def test_generate_privilege_log_work_product(self, detector, document_id):
        meta = {"from": "paralegal@firm.com", "to": ["attorney@firm.com"], "subject": "Litigation Memo", "extension": ".docx"}
        pr = PrivilegeResult(document_id=document_id, privilege_code="work_product", confidence=0.8)
        entry = detector.generate_privilege_log_entry(document_id, "Memo content.", meta, pr)
        assert "Work Product" in entry["description"]

    def test_privileged_email_scenario(self, detector, document_id, privileged_email, privileged_metadata):
        indicators = detector._check_privilege_keywords(privileged_email)
        assert len(indicators) >= 3  # attorney-client, privileged, legal advice

    def test_antitrust_no_privilege(self, detector, document_id, antitrust_email):
        result_sync = detector._check_privilege_keywords(antitrust_email)
        # Antitrust email shouldn't have privilege keywords (it's about destroying evidence)
        privilege_specific = [i for i in result_sync if i.get("keyword") in ("attorney-client", "legal advice")]
        assert len(privilege_specific) == 0

    @pytest.mark.asyncio
    async def test_batch_analysis(self, detector):
        docs = [
            {"id": uuid.uuid4(), "text": "Regular business email."},
            {"id": uuid.uuid4(), "text": "Privileged and confidential attorney-client communication."},
        ]
        results = await detector.analyze_batch(docs)
        assert len(results) == 2
