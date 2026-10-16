"""Audit trail and completion certificate data models."""

from typing import List, Optional
from pydantic import BaseModel, Field


class AuditEvent(BaseModel):
    """An immutable recorded state event in an agreement's lifecycle."""
    event_id: str
    agreement_id: str
    event_type: str  # CREATED, REVIEWED, REDLINED, SIGNED, EXECUTED, VERIFIED
    actor_email: str
    actor_role: str
    timestamp: str
    previous_hash: str
    new_hash: str
    details: str
    ip_address: Optional[str] = "127.0.0.1"


class AuditTrailCertificate(BaseModel):
    """Official DocuSign-like Certificate of Completion."""
    certificate_id: str
    agreement_id: str
    title: str
    contract_type: str
    parties: List[str] = Field(default_factory=list)
    initial_hash: str
    final_hash: str
    completed_at: str
    events: List[AuditEvent] = Field(default_factory=list)
    verification_token: str
