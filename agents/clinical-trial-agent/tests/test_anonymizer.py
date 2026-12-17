"""
Tests for phi/anonymizer.py — HIPAA Safe Harbor de-identification engine.

Covers:
- All 18 HIPAA Safe Harbor identifiers (names, addresses, dates, phone, fax,
  email, SSN, MRN, health plan, account, license, VIN, device ID, URLs,
  IP addresses, biometric, photos, unique IDs)
- Tokenization: same input always yields the same token
- Re-identification: tokens resolve back to originals
- Patient token creation and resolution
- Age capping at 89
- Date safe-harbor (year only)
- Geographic stripping (state only)
- Recursive de-identification of nested dicts/lists
- Empty/null input handling
"""

from __future__ import annotations

import pytest

from phi.anonymizer import PHIAnonymizer


@pytest.fixture
def anon() -> PHIAnonymizer:
    """Fresh anonymizer with local (no-Redis) store."""
    return PHIAnonymizer(redis_client=None)


# ---------------------------------------------------------------------------
# 1. Names
# ---------------------------------------------------------------------------

class TestNameDeIdentification:
    async def test_name_with_title_is_replaced(self, anon: PHIAnonymizer):
        text = "Attending physician is Dr. Robert Johnson."
        result = await anon.de_identify_text(text)
        assert "Robert Johnson" not in result
        assert "[NAME-" in result

    async def test_name_with_mrs_prefix(self, anon: PHIAnonymizer):
        text = "Patient Mrs. Sarah Williams presented with symptoms."
        result = await anon.de_identify_text(text)
        assert "Sarah Williams" not in result

    async def test_no_false_positive_on_regular_text(self, anon: PHIAnonymizer):
        text = "The condition is active and worsening."
        result = await anon.de_identify_text(text)
        assert result == text


# ---------------------------------------------------------------------------
# 2. Geographic data (address, ZIP, city/state)
# ---------------------------------------------------------------------------

class TestGeographicDeIdentification:
    async def test_street_address_replaced(self, anon: PHIAnonymizer):
        text = "Patient lives at 123 Main Street"
        result = await anon.de_identify_text(text)
        assert "123 Main Street" not in result
        assert "[ADDR-" in result

    async def test_zip_code_replaced(self, anon: PHIAnonymizer):
        text = "Zip code: 02115"
        result = await anon.de_identify_text(text)
        assert "02115" not in result

    async def test_city_state_replaced(self, anon: PHIAnonymizer):
        text = "Location: Boston, MA"
        result = await anon.de_identify_text(text)
        assert "Boston, MA" not in result

    async def test_strip_geographic_detail_keeps_state(self, anon: PHIAnonymizer):
        address = {"street": "123 Main St", "city": "Boston", "state": "MA", "zip": "02115"}
        result = await anon.strip_geographic_detail(address)
        assert result == {"state": "MA"}

    async def test_strip_geographic_detail_none(self, anon: PHIAnonymizer):
        result = await anon.strip_geographic_detail(None)
        assert result is None


# ---------------------------------------------------------------------------
# 3. Dates
# ---------------------------------------------------------------------------

class TestDateDeIdentification:
    async def test_mm_dd_yyyy_replaced(self, anon: PHIAnonymizer):
        text = "DOB: 03/15/1985"
        result = await anon.de_identify_text(text)
        assert "03/15/1985" not in result
        assert "[DATE-" in result

    async def test_yyyy_mm_dd_replaced(self, anon: PHIAnonymizer):
        text = "Diagnosis date: 2023-06-15"
        result = await anon.de_identify_text(text)
        assert "2023-06-15" not in result

    async def test_month_name_date_replaced(self, anon: PHIAnonymizer):
        text = "Surgery scheduled for January 15, 2024"
        result = await anon.de_identify_text(text)
        assert "January 15, 2024" not in result

    async def test_safe_date_from_datetime(self, anon: PHIAnonymizer):
        from datetime import datetime
        result = await anon.safe_date(datetime(2023, 6, 15))
        assert result == "2023"

    async def test_safe_date_from_string(self, anon: PHIAnonymizer):
        result = await anon.safe_date("2023-06-15")
        assert result == "2023"

    async def test_safe_date_none(self, anon: PHIAnonymizer):
        result = await anon.safe_date(None)
        assert result is None


# ---------------------------------------------------------------------------
# 4. Phone numbers
# ---------------------------------------------------------------------------

class TestPhoneDeIdentification:
    async def test_phone_number_replaced(self, anon: PHIAnonymizer):
        text = "Call: 617-555-1234"
        result = await anon.de_identify_text(text)
        assert "617-555-1234" not in result
        assert "[PHONE-" in result

    async def test_phone_with_area_code_parens(self, anon: PHIAnonymizer):
        text = "Phone: (617) 555-1234"
        result = await anon.de_identify_text(text)
        assert "(617) 555-1234" not in result


# ---------------------------------------------------------------------------
# 5. Fax numbers
# ---------------------------------------------------------------------------

class TestFaxDeIdentification:
    async def test_fax_number_replaced(self, anon: PHIAnonymizer):
        text = "fax: 617-555-5678"
        result = await anon.de_identify_text(text)
        assert "617-555-5678" not in result


# ---------------------------------------------------------------------------
# 6. Email addresses
# ---------------------------------------------------------------------------

class TestEmailDeIdentification:
    async def test_email_replaced(self, anon: PHIAnonymizer):
        text = "Contact: john.smith@hospital.org"
        result = await anon.de_identify_text(text)
        assert "john.smith@hospital.org" not in result
        assert "[EMAIL-" in result

    async def test_complex_email(self, anon: PHIAnonymizer):
        text = "Send results to patient_first.last+tag@sub.domain.co.uk"
        result = await anon.de_identify_text(text)
        assert "patient_first.last+tag@sub.domain.co.uk" not in result


# ---------------------------------------------------------------------------
# 7. SSN
# ---------------------------------------------------------------------------

class TestSSNDeIdentification:
    async def test_ssn_replaced(self, anon: PHIAnonymizer):
        text = "SSN: 123-45-6789"
        result = await anon.de_identify_text(text)
        assert "123-45-6789" not in result
        assert "[SSN-" in result


# ---------------------------------------------------------------------------
# 8. MRN
# ---------------------------------------------------------------------------

class TestMRNDeIdentification:
    async def test_mrn_replaced(self, anon: PHIAnonymizer):
        text = "MRN: ABC12345"
        result = await anon.de_identify_text(text)
        assert "MRN: ABC12345" not in result
        assert "[MRN-" in result

    async def test_mrn_hash_format(self, anon: PHIAnonymizer):
        text = "MR# XYZ789"
        result = await anon.de_identify_text(text)
        assert "MR# XYZ789" not in result


# ---------------------------------------------------------------------------
# 9. Health plan beneficiary numbers
# ---------------------------------------------------------------------------

class TestHealthPlanDeIdentification:
    async def test_health_plan_replaced(self, anon: PHIAnonymizer):
        text = "HPBN: HP123456"
        result = await anon.de_identify_text(text)
        assert "HPBN: HP123456" not in result
        assert "[HPBN-" in result


# ---------------------------------------------------------------------------
# 10. Account numbers
# ---------------------------------------------------------------------------

class TestAccountDeIdentification:
    async def test_account_number_replaced(self, anon: PHIAnonymizer):
        text = "Account: 123456789"
        result = await anon.de_identify_text(text)
        assert "Account: 123456789" not in result
        assert "[ACCT-" in result


# ---------------------------------------------------------------------------
# 11. Certificate / license numbers
# ---------------------------------------------------------------------------

class TestLicenseDeIdentification:
    async def test_license_replaced(self, anon: PHIAnonymizer):
        text = "License: LIC-12345"
        result = await anon.de_identify_text(text)
        assert "License: LIC-12345" not in result
        assert "[LIC-" in result


# ---------------------------------------------------------------------------
# 12. VIN
# ---------------------------------------------------------------------------

class TestVINDeIdentification:
    async def test_vin_replaced(self, anon: PHIAnonymizer):
        text = "Vehicle: 1HGBH41JXMN109186"
        result = await anon.de_identify_text(text)
        assert "1HGBH41JXMN109186" not in result
        assert "[VIN-" in result


# ---------------------------------------------------------------------------
# 13. Device identifiers
# ---------------------------------------------------------------------------

class TestDeviceIDDeIdentification:
    async def test_device_id_replaced(self, anon: PHIAnonymizer):
        text = "UDI: DEV123456789"
        result = await anon.de_identify_text(text)
        assert "UDI: DEV123456789" not in result
        assert "[DEV-" in result


# ---------------------------------------------------------------------------
# 14. URLs
# ---------------------------------------------------------------------------

class TestURLDeIdentification:
    async def test_url_replaced(self, anon: PHIAnonymizer):
        text = "Portal: https://patient-portal.hospital.org/records"
        result = await anon.de_identify_text(text)
        assert "https://patient-portal.hospital.org/records" not in result
        assert "[URL-" in result


# ---------------------------------------------------------------------------
# 15. IP addresses
# ---------------------------------------------------------------------------

class TestIPDeIdentification:
    async def test_ipv4_replaced(self, anon: PHIAnonymizer):
        text = "Client IP: 192.168.1.100"
        result = await anon.de_identify_text(text)
        assert "192.168.1.100" not in result
        assert "[IP-" in result

    async def test_ipv6_replaced(self, anon: PHIAnonymizer):
        text = "Address: 2001:0db8:85a3:0000:0000:8a2e:0370:7334"
        result = await anon.de_identify_text(text)
        assert "2001:0db8:85a3:0000:0000:8a2e:0370:7334" not in result


# ---------------------------------------------------------------------------
# 16. Biometric identifiers
# ---------------------------------------------------------------------------

class TestBiometricDeIdentification:
    async def test_biometric_replaced(self, anon: PHIAnonymizer):
        text = "fingerprint: abcdef1234567890abcdef1234567890"
        result = await anon.de_identify_text(text)
        assert "abcdef1234567890abcdef1234567890" not in result
        assert "[BIO-" in result


# ---------------------------------------------------------------------------
# 17. Photos (base64 / file refs)
# ---------------------------------------------------------------------------

class TestPhotoDeIdentification:
    async def test_image_filename_replaced(self, anon: PHIAnonymizer):
        text = "Attached: patient_face_front.jpg"
        result = await anon.de_identify_text(text)
        assert "patient_face_front.jpg" not in result
        assert "[PHOTO-" in result


# ---------------------------------------------------------------------------
# 18. Unique IDs (catch-all)
# ---------------------------------------------------------------------------

class TestUniqueIDDeIdentification:
    async def test_unique_id_replaced(self, anon: PHIAnonymizer):
        text = "ID: ABCD1234-5678-WXYZ"
        result = await anon.de_identify_text(text)
        assert "ID: ABCD1234-5678-WXYZ" not in result
        assert "[UID-" in result


# ---------------------------------------------------------------------------
# Tokenization consistency
# ---------------------------------------------------------------------------

class TestTokenization:
    async def test_deterministic_token(self, anon: PHIAnonymizer):
        """Same input always generates the same token."""
        t1 = await anon.de_identify_text("SSN: 123-45-6789")
        t2 = await anon.de_identify_text("SSN: 123-45-6789")
        assert t1 == t2

    async def test_different_inputs_different_tokens(self, anon: PHIAnonymizer):
        t1 = await anon.de_identify_text("SSN: 123-45-6789")
        t2 = await anon.de_identify_text("SSN: 987-65-4321")
        assert t1 != t2


# ---------------------------------------------------------------------------
# Re-identification
# ---------------------------------------------------------------------------

class TestReIdentification:
    async def test_re_identify_ssn(self, anon: PHIAnonymizer):
        original = "SSN: 123-45-6789"
        de_id = await anon.de_identify_text(original)
        re_id = await anon.re_identify_text(de_id)
        assert "123-45-6789" in re_id

    async def test_re_identify_email(self, anon: PHIAnonymizer):
        original = "Email: test@example.com"
        de_id = await anon.de_identify_text(original)
        re_id = await anon.re_identify_text(de_id)
        assert "test@example.com" in re_id

    async def test_re_identify_unknown_token_unchanged(self, anon: PHIAnonymizer):
        text = "Token [FAKE-00000000] is unknown"
        result = await anon.re_identify_text(text)
        assert "[FAKE-00000000]" in result


# ---------------------------------------------------------------------------
# Patient token
# ---------------------------------------------------------------------------

class TestPatientToken:
    async def test_create_patient_token(self, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        assert token.startswith("PT-")
        assert len(token) == 15  # "PT-" + 12 hex chars

    async def test_patient_token_deterministic(self, anon: PHIAnonymizer):
        t1 = await anon.create_patient_token("patient-001")
        t2 = await anon.create_patient_token("patient-001")
        assert t1 == t2

    async def test_resolve_patient_token(self, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        resolved = await anon.resolve_patient_token(token)
        assert resolved == "patient-001"

    async def test_resolve_unknown_token(self, anon: PHIAnonymizer):
        result = await anon.resolve_patient_token("PT-doesnotexist")
        assert result is None


# ---------------------------------------------------------------------------
# Age capping
# ---------------------------------------------------------------------------

class TestAgeCapping:
    async def test_age_below_89_unchanged(self, anon: PHIAnonymizer):
        assert await anon.cap_age(55) == 55

    async def test_age_at_89_unchanged(self, anon: PHIAnonymizer):
        assert await anon.cap_age(89) == 89

    async def test_age_above_89_capped(self, anon: PHIAnonymizer):
        assert await anon.cap_age(95) == 89
        assert await anon.cap_age(100) == 89

    async def test_age_none(self, anon: PHIAnonymizer):
        assert await anon.cap_age(None) is None


# ---------------------------------------------------------------------------
# Recursive de-identification (nested dicts and lists)
# ---------------------------------------------------------------------------

class TestRecursiveDeIdentification:
    async def test_de_identify_nested_dict(self, anon: PHIAnonymizer):
        record = {
            "name": "Dr. Jane Doe",
            "ssn": "123-45-6789",
            "nested": {"email": "jane@hospital.org"},
        }
        result = await anon.de_identify_record(record)
        assert "123-45-6789" not in str(result)
        assert "jane@hospital.org" not in str(result)

    async def test_de_identify_list_values(self, anon: PHIAnonymizer):
        record = {
            "phones": ["617-555-1234", "617-555-5678"],
        }
        result = await anon.de_identify_record(record)
        assert "617-555-1234" not in str(result)
        assert "617-555-5678" not in str(result)

    async def test_de_identify_preserves_non_string_values(self, anon: PHIAnonymizer):
        record = {"age": 55, "active": True, "score": 0.85}
        result = await anon.de_identify_record(record)
        assert result["age"] == 55
        assert result["active"] is True
        assert result["score"] == 0.85


# ---------------------------------------------------------------------------
# Empty / null handling
# ---------------------------------------------------------------------------

class TestEdgeCases:
    async def test_empty_string(self, anon: PHIAnonymizer):
        result = await anon.de_identify_text("")
        assert result == ""

    async def test_none_safe_date(self, anon: PHIAnonymizer):
        assert await anon.safe_date(None) is None

    async def test_malformed_date_string(self, anon: PHIAnonymizer):
        result = await anon.safe_date("not-a-date")
        assert result is None

    async def test_empty_record(self, anon: PHIAnonymizer):
        result = await anon.de_identify_record({})
        assert result == {}
