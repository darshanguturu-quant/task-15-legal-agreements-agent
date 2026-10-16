"""Signer and workflow models for DocuSign-like signing pipeline."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr
from src.config import SIGNER_STATUS_PENDING, SIGNER_STATUS_SIGNED, SIGNER_STATUS_DECLINED


class Signer(BaseModel):
    """An authorized party participating in contract signature."""
    name: str
    email: str
    role: str = "Signer"
    order_index: int = 1
    status: str = SIGNER_STATUS_PENDING
    signed_at: Optional[str] = None
    signature_hash: Optional[str] = None
    ip_address: Optional[str] = "127.0.0.1"
    signature_text: Optional[str] = None

    def is_signed(self) -> bool:
        return self.status == SIGNER_STATUS_SIGNED


class SigningWorkflow(BaseModel):
    """Routing and ordering configuration for agreement signatures."""
    routing_type: str = "SEQUENTIAL"  # SEQUENTIAL or PARALLEL
    signers: List[Signer] = Field(default_factory=list)

    def get_next_pending_signer(self) -> Optional[Signer]:
        """Return the next signer in sequence who has not yet signed."""
        if self.routing_type == "PARALLEL":
            for s in self.signers:
                if not s.is_signed():
                    return s
            return None

        # Sequential: find the lowest order_index that is not signed
        sorted_signers = sorted(self.signers, key=lambda s: s.order_index)
        for s in sorted_signers:
            if not s.is_signed():
                return s
        return None

    def all_signed(self) -> bool:
        """Check if all designated signers have signed."""
        return len(self.signers) > 0 and all(s.is_signed() for s in self.signers)
