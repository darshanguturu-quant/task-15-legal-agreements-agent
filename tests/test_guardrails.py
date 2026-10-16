"""Tests for security, tamper detection, and authority guardrails."""

from pathlib import Path
import pytest
from src.guardrails.path_guard import PathGuard
from src.guardrails.hash_guard import HashGuard, TamperDetectedError
from src.guardrails.authority_gate import AuthorityGate, SignatoryUnauthorizedError
from src.guardrails.redline_guard import RedlineGuard, RedlineValidationError
from src.models.signer import Signer, SigningWorkflow
from src.models.contract import ContractMetadata
from src.models.clause import ExtractedClause, ClauseType


def test_path_guard_safe_and_traversal(tmp_path: Path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    guard = PathGuard(sandbox)

    safe_file = sandbox / "contract.md"
    assert guard.is_safe(safe_file) is True
    assert guard.validate_safe_path(safe_file) == safe_file.resolve()

    traversal_file = tmp_path / "outside.txt"
    assert guard.is_safe(traversal_file) is False
    with pytest.raises(PermissionError):
        guard.validate_safe_path(traversal_file)


def test_hash_guard_sha256_and_tamper():
    text = "Agreement between Acme and Partner"
    h1 = HashGuard.compute_sha256(text)
    assert len(h1) == 64

    # Verification passes with matching content
    assert HashGuard.verify_integrity(text, h1) is True

    # Tamper detection raises error
    tampered = "Agreement between Acme and MALICIOUS"
    with pytest.raises(TamperDetectedError):
        HashGuard.verify_integrity(tampered, h1)


def test_authority_gate_financial_limits():
    meta = ContractMetadata(
        agreement_id="AGR-001",
        title="High Value Deal",
        contract_type="MSA",
        counterparty="Global Corp",
        effective_date="2026-10-15",
        financial_value=80000.0,
    )

    # Manager has $10,000 limit -> rejected
    manager = Signer(name="Mark Manager", email="m@acme.com", role="Manager")
    with pytest.raises(SignatoryUnauthorizedError):
        AuthorityGate.validate_signing_authority(manager, meta)

    # VP has $150,000 limit -> allowed
    vp = Signer(name="Valerie VP", email="v@acme.com", role="VP")
    AuthorityGate.validate_signing_authority(vp, meta)


def test_authority_gate_routing_order():
    s1 = Signer(name="Alice", email="alice@test.com", order_index=1)
    s2 = Signer(name="Bob", email="bob@test.com", order_index=2)
    wf = SigningWorkflow(routing_type="SEQUENTIAL", signers=[s1, s2])

    # Bob tries to sign before Alice
    with pytest.raises(SignatoryUnauthorizedError):
        AuthorityGate.validate_routing_turn("bob@test.com", wf)

    # Alice signs first -> OK
    first = AuthorityGate.validate_routing_turn("alice@test.com", wf)
    assert first.email == "alice@test.com"

    s1.status = "SIGNED"
    # Now Bob can sign
    second = AuthorityGate.validate_routing_turn("bob@test.com", wf)
    assert second.email == "bob@test.com"


def test_redline_guard_boundaries():
    text = "Line 1\nLine 2\nLine 3"
    # Valid bounds
    RedlineGuard.validate_redline_boundaries(text, 1, 3)

    # Out of bounds
    with pytest.raises(RedlineValidationError):
        RedlineGuard.validate_redline_boundaries(text, 1, 10)
