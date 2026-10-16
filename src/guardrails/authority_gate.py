"""Signatory authority and routing sequence validation gate."""

from typing import Optional
from src.config import SIGNING_LIMITS, HIGH_VALUE_THRESHOLD, RISK_HIGH, RISK_CRITICAL
from src.models.signer import Signer, SigningWorkflow
from src.models.contract import ContractMetadata


class SignatoryUnauthorizedError(Exception):
    """Raised when an unauthorized user attempts to sign or breaks routing sequence."""
    pass


class AuthorityGate:
    """Enforces corporate signing limits, roles, and sequential signing order."""

    @staticmethod
    def validate_signing_authority(signer: Signer, metadata: ContractMetadata) -> None:
        """Validate that signer possesses the financial and legal authority to execute."""
        # 1. Financial limit check
        limit = SIGNING_LIMITS.get(signer.role, 0.0)
        if metadata.financial_value > limit:
            raise SignatoryUnauthorizedError(
                f"Signer '{signer.name}' ({signer.role}) authority limit (${limit:,.2f}) "
                f"is exceeded by contract value (${metadata.financial_value:,.2f})."
            )

        # 2. High value or Critical risk requires executive level
        if (metadata.financial_value >= HIGH_VALUE_THRESHOLD or metadata.risk_score in {RISK_HIGH, RISK_CRITICAL}):
            authorized_roles = {"General Counsel", "VP", "CFO", "CEO", "President"}
            if signer.role not in authorized_roles:
                raise SignatoryUnauthorizedError(
                    f"Contract '{metadata.agreement_id}' requires Executive or General Counsel signature "
                    f"due to high financial/risk exposure. Role '{signer.role}' is not authorized."
                )

    @staticmethod
    def validate_routing_turn(signer_email: str, workflow: SigningWorkflow) -> Signer:
        """Validate that the requesting signer exists and is next in sequence."""
        # Check if signer exists in workflow
        matching_signer = next((s for s in workflow.signers if s.email.lower() == signer_email.lower()), None)
        if not matching_signer:
            raise SignatoryUnauthorizedError(
                f"Signer '{signer_email}' is not listed in agreement signing workflow."
            )

        if matching_signer.is_signed():
            raise SignatoryUnauthorizedError(
                f"Signer '{signer_email}' has already executed this agreement."
            )

        if workflow.routing_type == "SEQUENTIAL":
            # Must be the lowest un-signed order_index
            next_due = workflow.get_next_pending_signer()
            if next_due and next_due.email.lower() != signer_email.lower():
                raise SignatoryUnauthorizedError(
                    f"Out of order signature attempt. Next expected signer is '{next_due.email}' "
                    f"(Step {next_due.order_index}), but received '{signer_email}' (Step {matching_signer.order_index})."
                )

        return matching_signer
