"""Data models for contractual clause extraction and risk analysis."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel
from src.config import RISK_LOW, RISK_MEDIUM, RISK_HIGH, RISK_CRITICAL


class ClauseType(str, Enum):
    """Categorization of standard legal clauses."""
    LIMITATION_OF_LIABILITY = "LIMITATION_OF_LIABILITY"
    INDEMNIFICATION = "INDEMNIFICATION"
    CONFIDENTIALITY = "CONFIDENTIALITY"
    TERMINATION = "TERMINATION"
    GOVERNING_LAW = "GOVERNING_LAW"
    NON_COMPETE = "NON_COMPETE"
    PAYMENT_TERMS = "PAYMENT_TERMS"
    WARRANTY = "WARRANTY"
    INTELLECTUAL_PROPERTY = "INTELLECTUAL_PROPERTY"
    OTHER = "OTHER"


class ExtractedClause(BaseModel):
    """A discrete legal clause parsed from an agreement."""
    clause_type: ClauseType
    title: str
    text: str
    start_line: int
    end_line: int
    is_standard: bool = True
    risk_level: str = RISK_LOW
    risk_rationale: Optional[str] = None
    suggested_redline: Optional[str] = None
