"""Data models representing contracts, agreements, and their complete state."""

from datetime import datetime, timezone
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from src.config import STATUS_DRAFT, RISK_LOW
from src.models.signer import SigningWorkflow
from src.models.clause import ExtractedClause


class ContractMetadata(BaseModel):
    """Structured header metadata for an agreement."""
    agreement_id: str
    title: str
    contract_type: str
    counterparty: str
    effective_date: str
    expiration_date: Optional[str] = None
    financial_value: float = 0.0
    currency: str = "USD"
    governing_law: str = "Delaware, USA"
    status: str = STATUS_DRAFT
    risk_score: str = RISK_LOW
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    custom_fields: Dict[str, str] = Field(default_factory=dict)


class ContractAgreement(BaseModel):
    """Complete agreement including metadata, text body, and signature workflow."""
    metadata: ContractMetadata
    body_markdown: str
    raw_content: str
    extracted_clauses: List[ExtractedClause] = Field(default_factory=list)
    signing_workflow: SigningWorkflow = Field(default_factory=SigningWorkflow)
    original_sha256: str = ""
    current_sha256: str = ""
    file_path: Optional[str] = None
