"""Tests for E2B(R3) XML ICSR generation and ICH M2 validation."""

import pytest
from xml.etree.ElementTree import fromstring
from app.tools.generate_icsr import (
    handle_generate_icsr,
    _validate_e2b,
    _format_e2b_date,
    _get_receiver_id,
)
from datetime import datetime


@pytest.fixture
def complete_case_data():
    return {
        "case_number": "PV-2024-TEST001",
        "report_type": "spontaneous",
        "is_serious": True,
        "seriousness_criteria": ["hospitalization"],
        "receipt_date": "2024-06-15T10:00:00",
        "version": 1,
        "narrative": "Patient developed severe reaction after drug administration.",
        "reporter_qualification": "physician",
        "reporter_name": "Dr. Smith",
        "reporter_country": "US",
        "patient": {
            "initials": "JD", "age": 65, "sex": "male",
            "weight": 80, "height": 175,
            "medical_history": ["diabetes", "hypertension"],
        },
        "drugs": [
            {
                "drug_name": "sertraline", "generic_name": "sertraline",
                "dose": "50", "dose_unit": "mg", "route": "oral",
                "indication": "depression", "is_suspect": True,
                "action_taken": "withdrawn",
                "start_date": "2024-06-01", "end_date": "2024-06-15",
            },
        ],
        "events": [
            {
                "description": "Hyponatremia",
                "meddra_pt": "Hyponatraemia", "meddra_pt_code": "10021036",
                "onset_date": "2024-06-14",
                "outcome": "recovered", "is_serious": True,
            },
        ],
    }


class TestE2BGeneration:
    @pytest.mark.asyncio
    async def test_generate_e2b_r3(self, complete_case_data):
        result = await handle_generate_icsr({
            "case_data": complete_case_data, "format": "e2b_r3", "authority": "fda",
        })
        assert result["format"] == "e2b_r3"
        assert "xml_content" in result
        assert "<?xml" in result["xml_content"]

    @pytest.mark.asyncio
    async def test_xml_has_root_element(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        assert root.tag == "ichicsr"

    @pytest.mark.asyncio
    async def test_xml_has_header(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        header = root.find("ichicsrmessageheader")
        assert header is not None

    @pytest.mark.asyncio
    async def test_xml_has_safety_report(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        report = root.find("safetyreport")
        assert report is not None

    @pytest.mark.asyncio
    async def test_xml_has_patient(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        patient = root.find(".//patient")
        assert patient is not None

    @pytest.mark.asyncio
    async def test_xml_has_drug(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        drug = root.find(".//drug")
        assert drug is not None

    @pytest.mark.asyncio
    async def test_xml_has_reaction(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        reaction = root.find(".//reaction")
        assert reaction is not None

    @pytest.mark.asyncio
    async def test_seriousness_flag(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        serious = root.find(".//serious")
        assert serious is not None
        assert serious.text == "1"

    @pytest.mark.asyncio
    async def test_reporter_qualification(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "e2b_r3"})
        root = fromstring(result["xml_content"].replace('<?xml version="1.0" ?>\n', ''))
        qual = root.find(".//qualification")
        assert qual is not None
        assert qual.text == "1"  # physician

    @pytest.mark.asyncio
    async def test_empty_case_error(self):
        result = await handle_generate_icsr({"case_data": {}, "format": "e2b_r3"})
        # Should still generate something or return validation issues
        assert "xml_content" in result or "error" in result


class TestCIOMSGeneration:
    @pytest.mark.asyncio
    async def test_generate_cioms(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "cioms_i"})
        assert result["format"] == "cioms_i"
        assert "form_data" in result

    @pytest.mark.asyncio
    async def test_cioms_has_sections(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "cioms_i"})
        form = result["form_data"]
        assert "section_1_reporter" in form
        assert "section_2_patient" in form
        assert "section_3_reactions" in form
        assert "section_4_drugs" in form
        assert "section_5_narrative" in form

    @pytest.mark.asyncio
    async def test_cioms_narrative(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "cioms_i"})
        assert len(result.get("narrative", "")) > 50


class TestMedWatchGeneration:
    @pytest.mark.asyncio
    async def test_generate_medwatch(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "medwatch"})
        assert result["format"] == "medwatch"
        assert "form_data" in result

    @pytest.mark.asyncio
    async def test_medwatch_has_sections(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "medwatch"})
        form = result["form_data"]
        assert "section_a_patient" in form
        assert "section_b_events" in form
        assert "section_c_drugs" in form


class TestE2BValidation:
    def test_valid_case(self, complete_case_data):
        result = _validate_e2b(complete_case_data)
        assert result["is_valid"] is True
        assert result["passed"] >= 9

    def test_missing_patient(self):
        case = {"drugs": [{"drug_name": "test"}], "events": [{"description": "test"}]}
        result = _validate_e2b(case)
        assert result["checks"]["has_patient"] is False

    def test_missing_drugs(self):
        case = {"patient": {"age": 50}, "events": [{"description": "test"}]}
        result = _validate_e2b(case)
        assert result["checks"]["has_drugs"] is False

    def test_missing_events(self):
        case = {"patient": {"age": 50}, "drugs": [{"drug_name": "test"}]}
        result = _validate_e2b(case)
        assert result["checks"]["has_events"] is False

    def test_all_checks_present(self, complete_case_data):
        result = _validate_e2b(complete_case_data)
        assert len(result["checks"]) > 5


class TestE2BHelpers:
    def test_format_date_datetime(self):
        dt = datetime(2024, 6, 15)
        assert _format_e2b_date(dt) == "20240615"

    def test_format_date_string(self):
        assert _format_e2b_date("2024-06-15") == "20240615"

    def test_receiver_id_fda(self):
        assert _get_receiver_id("fda") == "FDA-MEDWATCH"

    def test_receiver_id_ema(self):
        assert _get_receiver_id("ema") == "EMA-EUDRAVIGILANCE"

    def test_receiver_id_unknown(self):
        assert _get_receiver_id("unknown") == "UNKNOWN"


class TestUnsupportedFormat:
    @pytest.mark.asyncio
    async def test_unsupported_format(self, complete_case_data):
        result = await handle_generate_icsr({"case_data": complete_case_data, "format": "invalid"})
        assert "error" in result
