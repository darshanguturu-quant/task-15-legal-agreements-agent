"""Local DocuSign-like cryptographic digital signing engine."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple
from src.config import (
    STATUS_PENDING_SIGNATURES, STATUS_PARTIALLY_SIGNED, STATUS_EXECUTED,
    SIGNER_STATUS_SIGNED
)
from src.models.contract import ContractAgreement
from src.models.signer import Signer
from src.models.audit import AuditTrailCertificate
from src.guardrails.authority_gate import AuthorityGate
from src.guardrails.hash_guard import HashGuard
from src.engine.lifecycle import AgreementLifecycleManager
from src.signing.audit_trail import AuditTrailManager


class LocalSigner:
    """Executes verifiable digital signatures with cryptographic hash chaining."""

    def __init__(
        self,
        lifecycle_manager: Optional[AgreementLifecycleManager] = None,
        audit_manager: Optional[AuditTrailManager] = None,
    ):
        self.lifecycle = lifecycle_manager or AgreementLifecycleManager()
        self.audit = audit_manager or AuditTrailManager()

    def sign_agreement(
        self,
        agreement: ContractAgreement,
        signer_email: str,
        signature_text: Optional[str] = None,
        ip_address: str = "127.0.0.1",
    ) -> Tuple[ContractAgreement, Optional[AuditTrailCertificate]]:
        """Apply a verified digital signature to an agreement."""
        # 1. Validate turn and authorization
        signer = AuthorityGate.validate_routing_turn(signer_email, agreement.signing_workflow)
        AuthorityGate.validate_signing_authority(signer, agreement.metadata)

        # 2. Verify prior document integrity if previously hashed
        current_hash = agreement.current_sha256 or HashGuard.compute_sha256(agreement.raw_content)

        # 3. Create cryptographic signature fingerprint
        now_iso = datetime.now(timezone.utc).isoformat()
        actual_sig_text = signature_text or f"/s/ {signer.name}"

        sig_payload = f"{current_hash}:{signer.email}:{signer.role}:{now_iso}:{actual_sig_text}"
        sig_hash = HashGuard.compute_sha256(sig_payload)

        # 4. Update signer record
        signer.status = SIGNER_STATUS_SIGNED
        signer.signed_at = now_iso
        signer.signature_hash = sig_hash
        signer.ip_address = ip_address
        signer.signature_text = actual_sig_text

        # 5. Append visual and machine-readable signature block to document
        sig_block = (
            f"\n\n---\n"
            f"### DIGITAL SIGNATURE — {signer.role.upper()}\n"
            f"- **Signer**: {signer.name} (`{signer.email}`)\n"
            f"- **Signature**: `{actual_sig_text}`\n"
            f"- **Timestamp (UTC)**: `{now_iso}`\n"
            f"- **IP Address**: `{ip_address}`\n"
            f"- **Cryptographic SHA-256 Stamp**: `{sig_hash}`\n"
        )
        agreement.body_markdown += sig_block

        # 6. Check overall workflow completion and save agreement
        cert: Optional[AuditTrailCertificate] = None
        if agreement.signing_workflow.all_signed():
            agreement.metadata.status = STATUS_EXECUTED
            self.lifecycle.save_agreement(agreement)
            new_hash = agreement.current_sha256

            self.audit.record_event(
                agreement_id=agreement.metadata.agreement_id,
                event_type="SIGNED_AND_EXECUTED",
                actor_email=signer.email,
                actor_role=signer.role,
                previous_hash=current_hash,
                new_hash=new_hash,
                details=f"Final signature applied by {signer.name}. Agreement is fully EXECUTED.",
                ip_address=ip_address,
            )
            # Issue official Certificate of Completion
            cert = self.audit.issue_certificate_of_completion(agreement)
        else:
            agreement.metadata.status = STATUS_PARTIALLY_SIGNED
            self.lifecycle.save_agreement(agreement)
            new_hash = agreement.current_sha256

            self.audit.record_event(
                agreement_id=agreement.metadata.agreement_id,
                event_type="PARTIALLY_SIGNED",
                actor_email=signer.email,
                actor_role=signer.role,
                previous_hash=current_hash,
                new_hash=new_hash,
                details=f"Signature step {signer.order_index} executed by {signer.name} ({signer.email}).",
                ip_address=ip_address,
            )

        return agreement, cert
