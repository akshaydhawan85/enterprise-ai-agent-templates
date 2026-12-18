"""Tests for document_processor.py -- 28 tests."""

import hashlib
import json
import uuid

import pytest

from app.services.document_processor import DocumentProcessor, MinHash


class TestMinHash:
    def test_minhash_init(self):
        mh = MinHash(num_perm=64)
        assert len(mh.hashvalues) == 64

    def test_minhash_update(self):
        mh = MinHash(num_perm=64)
        initial = list(mh.hashvalues)
        mh.update("hello world")
        assert mh.hashvalues != initial

    def test_minhash_jaccard_identical(self):
        mh1 = MinHash(num_perm=128)
        mh2 = MinHash(num_perm=128)
        for token in ["the", "quick", "brown", "fox"]:
            mh1.update(token)
            mh2.update(token)
        assert MinHash.jaccard(mh1, mh2) == 1.0

    def test_minhash_jaccard_completely_different(self):
        mh1 = MinHash(num_perm=128)
        mh2 = MinHash(num_perm=128)
        for i in range(50):
            mh1.update(f"alpha{i}")
            mh2.update(f"beta{i}")
        sim = MinHash.jaccard(mh1, mh2)
        assert sim < 0.3

    def test_minhash_jaccard_partial_overlap(self):
        mh1 = MinHash(num_perm=128)
        mh2 = MinHash(num_perm=128)
        shared = ["the", "quick", "brown", "fox", "jumps"]
        for t in shared:
            mh1.update(t)
            mh2.update(t)
        mh1.update("over")
        mh2.update("under")
        sim = MinHash.jaccard(mh1, mh2)
        assert 0.5 < sim < 1.0

    def test_minhash_different_num_perm_raises(self):
        mh1 = MinHash(num_perm=64)
        mh2 = MinHash(num_perm=128)
        with pytest.raises(ValueError):
            MinHash.jaccard(mh1, mh2)


class TestDocumentProcessor:
    def setup_method(self):
        self.processor = DocumentProcessor()

    def test_get_extension_pdf(self):
        assert self.processor._get_extension("report.pdf") == ".pdf"

    def test_get_extension_docx(self):
        assert self.processor._get_extension("Document.DOCX") == ".docx"

    def test_get_extension_no_ext(self):
        assert self.processor._get_extension("README") == ""

    def test_extract_plaintext(self):
        content = b"Hello, world!"
        text = self.processor.extract_text(content, ".txt")
        assert text == "Hello, world!"

    def test_extract_plaintext_unicode(self):
        content = "Hello, wörld! \u2603".encode("utf-8")
        text = self.processor.extract_text(content, ".txt")
        assert "wörld" in text

    def test_extract_html_strips_tags(self):
        content = b"<html><body><h1>Title</h1><p>Paragraph</p></body></html>"
        text = self.processor.extract_text(content, ".html")
        assert "Title" in text
        assert "Paragraph" in text
        assert "<h1>" not in text

    def test_extract_email_body(self):
        eml = b"From: test@test.com\nTo: recv@test.com\n\nThis is the body."
        text = self.processor.extract_text(eml, ".eml")
        assert "This is the body." in text

    def test_extract_json_dict(self):
        data = json.dumps({"channel": "general", "message": "hello"}).encode()
        text = self.processor.extract_text(data, ".json")
        assert "channel" in text
        assert "hello" in text

    def test_extract_json_list(self):
        data = json.dumps(["item1", "item2"]).encode()
        text = self.processor.extract_text(data, ".json")
        assert "item1" in text

    def test_extract_pdf_stub(self):
        text = self.processor.extract_text(b"%PDF-1.4", ".pdf")
        assert "PDF" in text

    def test_extract_docx_stub(self):
        text = self.processor.extract_text(b"PK", ".docx")
        assert "Word" in text

    def test_extract_metadata_basic(self):
        meta = self.processor.extract_metadata(b"content", ".txt", "test.txt")
        assert meta["file_name"] == "test.txt"
        assert meta["extension"] == ".txt"
        assert meta["file_size"] == 7

    def test_extract_email_headers(self):
        eml = b"From: alice@test.com\nTo: bob@test.com\nSubject: Hello\nMessage-ID: <123@test>\n\nBody"
        meta = self.processor.extract_metadata(eml, ".eml", "test.eml")
        assert meta.get("from") == "alice@test.com"
        assert meta.get("subject") == "Hello"
        assert meta.get("message_id") == "<123@test>"

    def test_extract_email_headers_multiple_to(self):
        eml = b"From: a@x.com\nTo: b@x.com, c@x.com\nCc: d@x.com\n\nBody"
        meta = self.processor.extract_metadata(eml, ".eml", "test.eml")
        assert len(meta.get("to", [])) == 2
        assert len(meta.get("cc", [])) == 1

    def test_compute_minhash(self):
        text = "the quick brown fox jumps over the lazy dog"
        mh = self.processor.compute_minhash(text)
        assert isinstance(mh, MinHash)
        assert len(mh.hashvalues) == self.processor.num_perm

    def test_check_near_duplicate_identical(self):
        text = "the quick brown fox jumps over the lazy dog " * 10
        is_dup, score = self.processor.check_near_duplicate(text, text)
        assert is_dup is True
        assert score == 1.0

    def test_check_near_duplicate_different(self):
        text_a = "the quick brown fox " * 20
        text_b = "lorem ipsum dolor sit amet " * 20
        is_dup, score = self.processor.check_near_duplicate(text_a, text_b)
        assert is_dup is False
        assert score < 0.5

    def test_check_near_duplicate_similar(self):
        base = "the quick brown fox jumps over the lazy dog and then "
        text_a = base * 10 + "runs away"
        text_b = base * 10 + "sits down"
        is_dup, score = self.processor.check_near_duplicate(text_a, text_b)
        # True shingle Jaccard is 11/15 = 0.733; a 128-permutation MinHash estimate has a standard
        # error of about 0.04, so allow a little under it
        assert score > 0.6

    def test_group_family(self):
        from unittest.mock import MagicMock
        email = MagicMock()
        email.family_id = None
        email.id = uuid.uuid4()
        att1 = MagicMock()
        att1.family_id = None
        att2 = MagicMock()
        att2.family_id = None
        fam_id = self.processor.group_family(email, [att1, att2])
        assert email.family_id == fam_id
        assert att1.family_id == fam_id
        assert att2.family_id == fam_id
        assert att1.parent_id == email.id

    def test_extract_json_metadata_channel(self):
        data = json.dumps({"channel": "legal-team", "sender": "alice"}).encode()
        meta = self.processor._parse_json_metadata(data)
        assert meta.get("title") == "legal-team"
        assert meta.get("author") == "alice"

    def test_extract_email_references(self):
        eml = b"From: a@x.com\nReferences: <ref1> <ref2>\nIn-Reply-To: <ref2>\n\nBody"
        meta = self.processor.extract_metadata(eml, ".eml", "test.eml")
        assert meta.get("in_reply_to") == "<ref2>"
        refs = meta.get("references", [])
        assert "<ref1>" in refs
        assert "<ref2>" in refs

    def test_empty_content_extraction(self):
        text = self.processor.extract_text(b"", ".txt")
        assert text == ""

    def test_binary_fallback_extraction(self):
        text = self.processor.extract_text(b"\x00\x01\x02", ".bin")
        assert isinstance(text, str)

    def test_supported_extensions(self):
        assert ".pdf" in self.processor.supported_extensions
        assert ".docx" in self.processor.supported_extensions
        assert ".eml" in self.processor.supported_extensions

    def test_csv_extraction(self):
        content = b"name,age\nAlice,30\nBob,25"
        text = self.processor.extract_text(content, ".csv")
        assert "Alice" in text
        assert "Bob" in text
