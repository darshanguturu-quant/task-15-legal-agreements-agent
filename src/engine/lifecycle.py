"""Agreement lifecycle and disk serialization manager."""

import re
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from src.config import (
    AGREEMENTS_DIR, DRAFTS_DIR, IN_REVIEW_DIR, EXECUTED_DIR,
    STATUS_DRAFT, STATUS_IN_REVIEW, STATUS_PENDING_SIGNATURES,
    STATUS_PARTIALLY_SIGNED, STATUS_EXECUTED, VALID_STATUSES
)
from src.models.contract import ContractMetadata, ContractAgreement
from src.models.signer import Signer, SigningWorkflow
from src.guardrails.path_guard import PathGuard
from src.guardrails.hash_guard import HashGuard


class InvalidStateTransitionError(Exception):
    """Raised when an illegal contract lifecycle transition is attempted."""
    pass


class AgreementLifecycleManager:
    """Manages persistence, retrieval, and lifecycle state changes of contracts."""

    ALLOWED_TRANSITIONS = {
        STATUS_DRAFT: {STATUS_IN_REVIEW, STATUS_PENDING_SIGNATURES},
        STATUS_IN_REVIEW: {STATUS_PENDING_SIGNATURES, STATUS_DRAFT},
        STATUS_PENDING_SIGNATURES: {STATUS_PARTIALLY_SIGNED, STATUS_EXECUTED, STATUS_IN_REVIEW},
        STATUS_PARTIALLY_SIGNED: {STATUS_PARTIALLY_SIGNED, STATUS_EXECUTED},
        STATUS_EXECUTED: set(),  # Final state
    }

    def __init__(self, base_dir: Path = AGREEMENTS_DIR):
        self.base_dir = Path(base_dir).resolve()
        self.drafts_dir = self.base_dir / "drafts"
        self.in_review_dir = self.base_dir / "in_review"
        self.executed_dir = self.base_dir / "executed"
        self.path_guard = PathGuard(self.base_dir)
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.drafts_dir.mkdir(parents=True, exist_ok=True)
        self.in_review_dir.mkdir(parents=True, exist_ok=True)
        self.executed_dir.mkdir(parents=True, exist_ok=True)

    def _get_target_dir(self, status: str) -> Path:
        if status == STATUS_EXECUTED:
            return self.executed_dir
        elif status in {STATUS_IN_REVIEW, STATUS_PENDING_SIGNATURES, STATUS_PARTIALLY_SIGNED}:
            return self.in_review_dir
        return self.drafts_dir

    def save_agreement(self, agreement: ContractAgreement) -> Path:
        """Persist agreement with YAML frontmatter to disk in the appropriate status directory."""
        target_dir = self._get_target_dir(agreement.metadata.status)
        file_name = f"{agreement.metadata.agreement_id}.md"
        target_path = target_dir / file_name

        self.path_guard.validate_safe_path(target_path)

        # Build clean YAML frontmatter
        fm = {
            "agreement_id": agreement.metadata.agreement_id,
            "title": agreement.metadata.title,
            "contract_type": agreement.metadata.contract_type,
            "counterparty": agreement.metadata.counterparty,
            "effective_date": agreement.metadata.effective_date,
            "expiration_date": agreement.metadata.expiration_date,
            "financial_value": agreement.metadata.financial_value,
            "currency": agreement.metadata.currency,
            "governing_law": agreement.metadata.governing_law,
            "status": agreement.metadata.status,
            "risk_score": agreement.metadata.risk_score,
            "routing_type": agreement.signing_workflow.routing_type,
            "original_sha256": agreement.original_sha256,
            "signers": [s.model_dump() for s in agreement.signing_workflow.signers],
        }

        yaml_str = yaml.dump(fm, sort_keys=False)
        full_content = f"---\n{yaml_str}---\n\n{agreement.body_markdown.strip()}\n"

        # Atomic write
        temp_path = target_path.with_suffix(".tmp")
        temp_path.write_text(full_content, encoding="utf-8")
        temp_path.replace(target_path)

        # Clean up old file if moving directories
        if agreement.file_path and Path(agreement.file_path).exists() and Path(agreement.file_path).resolve() != target_path.resolve():
            try:
                Path(agreement.file_path).unlink()
            except OSError:
                pass

        agreement.file_path = str(target_path)
        agreement.raw_content = full_content
        agreement.current_sha256 = HashGuard.compute_sha256(full_content)
        return target_path

    def load_agreement(self, agreement_id_or_path: str) -> ContractAgreement:
        """Load an agreement by agreement_id or file path."""
        file_path: Optional[Path] = None

        if Path(agreement_id_or_path).exists():
            file_path = Path(agreement_id_or_path).resolve()
        else:
            # Search across all directories
            for d in [self.drafts_dir, self.in_review_dir, self.executed_dir]:
                candidate = d / f"{agreement_id_or_path}.md"
                if candidate.exists():
                    file_path = candidate
                    break

        if not file_path or not file_path.exists():
            raise FileNotFoundError(f"Agreement '{agreement_id_or_path}' not found in {self.base_dir}")

        self.path_guard.validate_safe_path(file_path)

        raw = file_path.read_text(encoding="utf-8", errors="ignore")
        return self.parse_agreement_text(raw, file_path=file_path)

    def parse_agreement_text(self, text: str, file_path: Optional[Path] = None) -> ContractAgreement:
        """Parse raw agreement text with YAML frontmatter into ContractAgreement."""
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
        if not match:
            # Fallback if no frontmatter
            body = text.strip()
            meta = ContractMetadata(
                agreement_id="AGR-UNKNOWN",
                title="Untitled Agreement",
                contract_type="CUSTOM",
                counterparty="Unknown",
                effective_date="2026-10-15",
            )
            sha = HashGuard.compute_sha256(text)
            return ContractAgreement(
                metadata=meta,
                body_markdown=body,
                raw_content=text,
                original_sha256=sha,
                current_sha256=sha,
                file_path=str(file_path) if file_path else None,
            )

        fm_text = match.group(1)
        body = match.group(2).strip()

        data = yaml.safe_load(fm_text) or {}

        signers_data = data.get("signers", [])
        signers = [Signer(**s) for s in signers_data]
        workflow = SigningWorkflow(
            routing_type=data.get("routing_type", "SEQUENTIAL"),
            signers=signers,
        )

        metadata = ContractMetadata(
            agreement_id=data.get("agreement_id", "AGR-001"),
            title=data.get("title", "Contract Agreement"),
            contract_type=data.get("contract_type", "CUSTOM"),
            counterparty=data.get("counterparty", "Counterparty"),
            effective_date=str(data.get("effective_date", "2026-10-15")),
            expiration_date=data.get("expiration_date"),
            financial_value=float(data.get("financial_value", 0.0)),
            currency=data.get("currency", "USD"),
            governing_law=data.get("governing_law", "Delaware, USA"),
            status=data.get("status", STATUS_DRAFT),
            risk_score=data.get("risk_score", "LOW"),
        )

        orig_sha = data.get("original_sha256") or HashGuard.compute_sha256(text)

        return ContractAgreement(
            metadata=metadata,
            body_markdown=body,
            raw_content=text,
            signing_workflow=workflow,
            original_sha256=orig_sha,
            current_sha256=HashGuard.compute_sha256(text),
            file_path=str(file_path) if file_path else None,
        )

    def transition_state(self, agreement: ContractAgreement, new_status: str) -> None:
        """Validate and apply a lifecycle state transition."""
        curr = agreement.metadata.status
        if new_status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {new_status}")

        allowed = self.ALLOWED_TRANSITIONS.get(curr, set())
        if new_status not in allowed and curr != new_status:
            raise InvalidStateTransitionError(
                f"Cannot transition contract '{agreement.metadata.agreement_id}' "
                f"from status '{curr}' to '{new_status}'. Allowed: {list(allowed)}"
            )

        agreement.metadata.status = new_status
        self.save_agreement(agreement)

    def list_agreements(self) -> List[ContractAgreement]:
        """List all agreements across all directories."""
        results: List[ContractAgreement] = []
        for d in [self.drafts_dir, self.in_review_dir, self.executed_dir]:
            if not d.exists():
                continue
            for f in d.glob("*.md"):
                try:
                    agr = self.load_agreement(str(f))
                    results.append(agr)
                except Exception:
                    pass
        return results
