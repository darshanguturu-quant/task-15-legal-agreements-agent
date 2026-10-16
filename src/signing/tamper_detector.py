"""Tamper detection engine validating cryptographic hash chains and signature blocks."""

import re
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel
from src.models.contract import ContractAgreement
from src.guardrails.hash_guard import HashGuard
from src.signing.audit_trail import AuditTrailManager


class VerificationResult(BaseModel):
    """Result of cryptographic contract verification."""
    is_valid: bool
    agreement_id: str
    status: str
    errors: List[str]
    audit_events_count: int
    has_certificate: bool
    certificate_id: Optional[str] = None


class TamperDetector:
    """Detects post-signing modifications, broken hash chains, and invalid signatures."""

    def __init__(self, audit_manager: Optional[AuditTrailManager] = None):
        self.audit = audit_manager or AuditTrailManager()

    def verify_agreement(self, agreement: ContractAgreement) -> VerificationResult:
        """Thoroughly inspect an agreement for any tampering or invalid signatures."""
        errors: List[str] = []
        agreement_id = agreement.metadata.agreement_id

        # 1. Verify disk hash if file_path is present
        current_doc_sha = agreement.current_sha256
        if agreement.file_path and Path(agreement.file_path).exists():
            disk_sha = HashGuard.compute_file_sha256(Path(agreement.file_path))
            current_doc_sha = disk_sha
            if agreement.current_sha256 and disk_sha != agreement.current_sha256:
                errors.append(
                    f"Disk content hash ({disk_sha}) does not match recorded document hash ({agreement.current_sha256})."
                )

        # 2. Check audit trail events
        events = self.audit.load_events(agreement_id)
        if not events and agreement.signing_workflow.all_signed():
            errors.append(f"No audit vault records found for executed contract '{agreement_id}'.")

        # 3. Verify event chain integrity and check against current document
        for i in range(1, len(events)):
            if events[i].previous_hash != events[i - 1].new_hash:
                errors.append(
                    f"Audit event chain broken between event {events[i-1].event_id} and {events[i].event_id}."
                )

        if events and agreement.signing_workflow.all_signed():
            expected_final_hash = events[-1].new_hash
            if current_doc_sha != expected_final_hash:
                errors.append(
                    f"Document tamper detected! Current file hash ({current_doc_sha}) "
                    f"does not match final audit vault hash ({expected_final_hash})."
                )

        # 4. Verify signature blocks in document body
        for signer in agreement.signing_workflow.signers:
            if signer.is_signed():
                if not signer.signature_hash:
                    errors.append(f"Signer '{signer.email}' is marked signed but lacks signature hash.")
                else:
                    # Check if signature stamp exists in document text
                    if signer.signature_hash not in agreement.body_markdown:
                        errors.append(
                            f"Signature stamp for '{signer.email}' (`{signer.signature_hash[:10]}...`) missing from contract text."
                        )

        # 5. Check Certificate of Completion
        cert_path = self.audit.certs_dir / f"{agreement_id}_certificate.json"
        has_cert = cert_path.exists()
        cert_id = None
        if has_cert:
            try:
                import json
                with open(cert_path, "r", encoding="utf-8") as f:
                    cdata = json.load(f)
                    cert_id = cdata.get("certificate_id")
                    cert_final_hash = cdata.get("final_hash")
                    if cert_final_hash and current_doc_sha != cert_final_hash:
                        errors.append(
                            f"Certificate discrepancy: file hash ({current_doc_sha}) "
                            f"does not match Certificate final_hash ({cert_final_hash})."
                        )
            except Exception:
                pass

        is_valid = len(errors) == 0

        return VerificationResult(
            is_valid=is_valid,
            agreement_id=agreement_id,
            status=agreement.metadata.status,
            errors=errors,
            audit_events_count=len(events),
            has_certificate=has_cert,
            certificate_id=cert_id,
        )
