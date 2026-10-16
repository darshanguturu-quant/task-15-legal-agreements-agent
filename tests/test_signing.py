"""Tests for digital signing, cryptographic audit chains, and tamper verification."""

from src.config import CONTRACT_TYPE_NDA, STATUS_PARTIALLY_SIGNED, STATUS_EXECUTED
from src.signing.signer import LocalSigner
from src.signing.tamper_detector import TamperDetector
from src.guardrails.hash_guard import HashGuard


def test_sequential_signing_and_certificate_issuance(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    lm = temp_workspace["lifecycle"]
    audit = temp_workspace["audit"]

    agr = tm.render_contract(CONTRACT_TYPE_NDA, {}, sample_signers)
    lm.save_agreement(agr)

    signer_engine = LocalSigner(lifecycle_manager=lm, audit_manager=audit)

    # Step 1: Signer 1 signs
    agr, cert1 = signer_engine.sign_agreement(agr, "awalker@acme.com", "/s/ Alice Walker")
    assert agr.metadata.status == STATUS_PARTIALLY_SIGNED
    assert cert1 is None
    assert "/s/ Alice Walker" in agr.body_markdown

    # Step 2: Signer 2 signs -> complete execution
    agr, cert2 = signer_engine.sign_agreement(agr, "bsmith@partner.com", "/s/ Bob Smith")
    assert agr.metadata.status == STATUS_EXECUTED
    assert cert2 is not None
    assert cert2.certificate_id.startswith("CERT-")
    assert len(cert2.events) == 2

    # Step 3: Verify with TamperDetector
    detector = TamperDetector(audit_manager=audit)
    res = detector.verify_agreement(agr)
    assert res.is_valid is True
    assert res.has_certificate is True
    assert len(res.errors) == 0


def test_tamper_detector_catches_unauthorized_edits(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    lm = temp_workspace["lifecycle"]
    audit = temp_workspace["audit"]

    agr = tm.render_contract(CONTRACT_TYPE_NDA, {}, sample_signers)
    lm.save_agreement(agr)

    signer_engine = LocalSigner(lifecycle_manager=lm, audit_manager=audit)
    agr, _ = signer_engine.sign_agreement(agr, "awalker@acme.com", "/s/ Alice")
    agr, _ = signer_engine.sign_agreement(agr, "bsmith@partner.com", "/s/ Bob")

    # Tamper with the executed agreement on disk directly
    file_path = lm.executed_dir / f"{agr.metadata.agreement_id}.md"
    content = file_path.read_text(encoding="utf-8")
    tampered_content = content.replace("Alice", "Eve_Attacker")
    file_path.write_text(tampered_content, encoding="utf-8")

    # Verification must catch the discrepancy
    detector = TamperDetector(audit_manager=audit)
    reloaded = lm.load_agreement(agr.metadata.agreement_id)
    res = detector.verify_agreement(reloaded)
    assert res.is_valid is False
    assert any("does not match" in e or "missing" in e for e in res.errors)
