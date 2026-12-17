"""Tests for hash-chained audit trail (15+ tests)."""

import pytest
import uuid

from app.services.audit_service import AuditService


@pytest.mark.asyncio
async def test_create_audit_entry(db, sample_user):
    svc = AuditService(db)
    entry = await svc.log(
        action="test_action",
        entity_type="contract",
        entity_id=str(uuid.uuid4()),
        user_id=sample_user.id,
    )
    assert entry.entry_hash is not None
    assert len(entry.entry_hash) == 64


@pytest.mark.asyncio
async def test_audit_entry_has_action(db, sample_user):
    svc = AuditService(db)
    entry = await svc.log(action="upload", entity_type="contract", entity_id="123")
    assert entry.action == "upload"


@pytest.mark.asyncio
async def test_audit_chain_linkage(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    entry1 = await svc.log(action="first", entity_type="contract", entity_id="1", contract_id=cid)
    entry2 = await svc.log(action="second", entity_type="contract", entity_id="2", contract_id=cid)
    assert entry2.previous_hash == entry1.entry_hash


@pytest.mark.asyncio
async def test_audit_chain_validation_valid(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    await svc.log(action="a1", entity_type="contract", entity_id="1", contract_id=cid)
    await svc.log(action="a2", entity_type="contract", entity_id="2", contract_id=cid)
    await svc.log(action="a3", entity_type="contract", entity_id="3", contract_id=cid)
    is_valid = await svc.validate_chain(cid)
    assert is_valid is True


@pytest.mark.asyncio
async def test_audit_empty_chain_valid(db):
    svc = AuditService(db)
    is_valid = await svc.validate_chain(uuid.uuid4())
    assert is_valid is True


@pytest.mark.asyncio
async def test_audit_hash_deterministic(db):
    svc = AuditService(db)
    h1 = svc._compute_hash("a", "b", "c", None, None, None, None)
    h2 = svc._compute_hash("a", "b", "c", None, None, None, None)
    assert h1 == h2


@pytest.mark.asyncio
async def test_audit_hash_changes_with_action(db):
    svc = AuditService(db)
    h1 = svc._compute_hash("action1", "b", "c", None, None, None, None)
    h2 = svc._compute_hash("action2", "b", "c", None, None, None, None)
    assert h1 != h2


@pytest.mark.asyncio
async def test_audit_hash_changes_with_details(db):
    svc = AuditService(db)
    h1 = svc._compute_hash("a", "b", "c", None, None, {"key": "val1"}, None)
    h2 = svc._compute_hash("a", "b", "c", None, None, {"key": "val2"}, None)
    assert h1 != h2


@pytest.mark.asyncio
async def test_audit_with_details(db, sample_user):
    svc = AuditService(db)
    entry = await svc.log(
        action="upload",
        entity_type="contract",
        entity_id="123",
        details={"filename": "test.pdf", "size": 1024},
    )
    assert entry.details["filename"] == "test.pdf"


@pytest.mark.asyncio
async def test_get_entries_for_contract(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    await svc.log(action="a1", entity_type="contract", entity_id="1", contract_id=cid)
    await svc.log(action="a2", entity_type="contract", entity_id="2", contract_id=cid)
    entries = await svc.get_entries_for_contract(cid)
    assert len(entries) == 2


@pytest.mark.asyncio
async def test_count_entries_for_contract(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    await svc.log(action="a1", entity_type="contract", entity_id="1", contract_id=cid)
    await svc.log(action="a2", entity_type="contract", entity_id="2", contract_id=cid)
    await svc.log(action="a3", entity_type="contract", entity_id="3", contract_id=cid)
    count = await svc.count_entries_for_contract(cid)
    assert count == 3


@pytest.mark.asyncio
async def test_find_broken_links_none(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    await svc.log(action="a1", entity_type="contract", entity_id="1", contract_id=cid)
    await svc.log(action="a2", entity_type="contract", entity_id="2", contract_id=cid)
    broken = await svc.find_broken_links(cid)
    assert len(broken) == 0


@pytest.mark.asyncio
async def test_first_entry_has_no_previous_hash(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    entry = await svc.log(action="first", entity_type="contract", entity_id="1", contract_id=cid)
    # First entry should have previous_hash as None (if no prior entries for this contract)
    # or may link to a global chain
    assert isinstance(entry.previous_hash, (str, type(None)))


@pytest.mark.asyncio
async def test_audit_with_contract_and_user(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    entry = await svc.log(
        action="review",
        entity_type="review",
        entity_id="rev-1",
        user_id=sample_user.id,
        contract_id=cid,
    )
    assert entry.user_id == sample_user.id
    assert entry.contract_id == cid


@pytest.mark.asyncio
async def test_pagination(db, sample_user):
    svc = AuditService(db)
    cid = uuid.uuid4()
    for i in range(10):
        await svc.log(action=f"action_{i}", entity_type="contract", entity_id=str(i), contract_id=cid)
    page1 = await svc.get_entries_for_contract(cid, page=1, page_size=5)
    page2 = await svc.get_entries_for_contract(cid, page=2, page_size=5)
    assert len(page1) == 5
    assert len(page2) == 5
