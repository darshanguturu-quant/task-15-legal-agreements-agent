"""Unit tests for Pydantic models."""

from src.models.signer import Signer, SigningWorkflow
from src.models.clause import ClauseType, ExtractedClause
from src.models.contract import ContractMetadata, ContractAgreement
from src.models.audit import AuditEvent, AuditTrailCertificate


def test_signer_model():
    s = Signer(name="Jane Doe", email="jdoe@example.com", role="Director", order_index=1)
    assert s.name == "Jane Doe"
    assert s.is_signed() is False

    s.status = "SIGNED"
    assert s.is_signed() is True


def test_signing_workflow_sequential():
    s1 = Signer(name="Signer 1", email="s1@test.com", order_index=1)
    s2 = Signer(name="Signer 2", email="s2@test.com", order_index=2)
    wf = SigningWorkflow(routing_type="SEQUENTIAL", signers=[s1, s2])

    assert wf.all_signed() is False
    next_s = wf.get_next_pending_signer()
    assert next_s is not None
    assert next_s.email == "s1@test.com"

    s1.status = "SIGNED"
    next_s2 = wf.get_next_pending_signer()
    assert next_s2 is not None
    assert next_s2.email == "s2@test.com"

    s2.status = "SIGNED"
    assert wf.all_signed() is True
    assert wf.get_next_pending_signer() is None


def test_contract_metadata_and_agreement():
    meta = ContractMetadata(
        agreement_id="AGR-TEST-001",
        title="Test Agreement",
        contract_type="NDA",
        counterparty="Test Corp",
        effective_date="2026-10-15",
        financial_value=10000.0,
    )
    agr = ContractAgreement(
        metadata=meta,
        body_markdown="# Test Body",
        raw_content="# Test Raw",
        original_sha256="abc123",
        current_sha256="abc123",
    )
    assert agr.metadata.agreement_id == "AGR-TEST-001"
    assert agr.metadata.financial_value == 10000.0


def test_extracted_clause_model():
    c = ExtractedClause(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        title="Limitation of Liability",
        text="Liability is capped at $50k.",
        start_line=10,
        end_line=15,
        risk_level="LOW",
    )
    assert c.clause_type == ClauseType.LIMITATION_OF_LIABILITY
    assert c.is_standard is True
