"""Contract risk analysis engine scoring clauses against corporate playbook rules."""

import re
from typing import List, Optional
from pydantic import BaseModel, Field
from src.config import RISK_LOW, RISK_MEDIUM, RISK_HIGH, RISK_CRITICAL
from src.models.clause import ClauseType, ExtractedClause
from src.models.contract import ContractAgreement


class ContractRiskReport(BaseModel):
    """Overall risk evaluation summary of a contract."""
    agreement_id: str
    overall_risk: str
    risk_score_numeric: float  # 0.0 (safe) to 10.0 (extreme risk)
    flagged_clauses_count: int
    critical_issues: List[str] = Field(default_factory=list)
    high_issues: List[str] = Field(default_factory=list)
    medium_issues: List[str] = Field(default_factory=list)
    clauses: List[ExtractedClause] = Field(default_factory=list)


class RiskAnalyzer:
    """Evaluates legal clauses against playbook criteria and flags dangerous terms."""

    def analyze_agreement(self, agreement: ContractAgreement) -> ContractRiskReport:
        """Run complete risk evaluation on an agreement."""
        clauses = agreement.extracted_clauses
        critical_issues: List[str] = []
        high_issues: List[str] = []
        medium_issues: List[str] = []

        for c in clauses:
            self._evaluate_clause(c)
            if c.risk_level == RISK_CRITICAL:
                critical_issues.append(f"{c.title}: {c.risk_rationale}")
            elif c.risk_level == RISK_HIGH:
                high_issues.append(f"{c.title}: {c.risk_rationale}")
            elif c.risk_level == RISK_MEDIUM:
                medium_issues.append(f"{c.title}: {c.risk_rationale}")

        # Compute aggregate score
        numeric_score = (
            len(critical_issues) * 4.0 +
            len(high_issues) * 2.5 +
            len(medium_issues) * 1.0
        )
        numeric_score = min(numeric_score, 10.0)

        if critical_issues:
            overall_risk = RISK_CRITICAL
        elif high_issues:
            overall_risk = RISK_HIGH
        elif medium_issues:
            overall_risk = RISK_MEDIUM
        else:
            overall_risk = RISK_LOW

        agreement.metadata.risk_score = overall_risk

        return ContractRiskReport(
            agreement_id=agreement.metadata.agreement_id,
            overall_risk=overall_risk,
            risk_score_numeric=round(numeric_score, 1),
            flagged_clauses_count=len(critical_issues) + len(high_issues) + len(medium_issues),
            critical_issues=critical_issues,
            high_issues=high_issues,
            medium_issues=medium_issues,
            clauses=clauses,
        )

    def _evaluate_clause(self, clause: ExtractedClause) -> None:
        """Evaluate an individual clause and populate risk attributes."""
        text_lower = clause.text.lower()

        # 1. Limitation of Liability
        if clause.clause_type == ClauseType.LIMITATION_OF_LIABILITY:
            if any(k in text_lower for k in ["uncapped", "unlimited liability", "no limitation", "without limitation"]):
                clause.risk_level = RISK_CRITICAL
                clause.risk_rationale = "Uncapped liability exposes the company to unbounded direct and indirect financial claims."
                clause.suggested_redline = (
                    "TOTAL CUMULATIVE LIABILITY OF EITHER PARTY ARISING OUT OF THIS AGREEMENT "
                    "SHALL BE LIMITED TO THE TOTAL FEES PAID OR PAYABLE IN THE PRECEDING TWELVE (12) MONTHS."
                )
                clause.is_standard = False
                return

            if "sole and exclusive remedy" not in text_lower and "consequential" not in text_lower:
                clause.risk_level = RISK_MEDIUM
                clause.risk_rationale = "Liability clause does not explicitly exclude indirect, special, and consequential damages."
                clause.suggested_redline = (
                    "NEITHER PARTY SHALL BE LIABLE FOR ANY INDIRECT, SPECIAL, INCIDENTAL, PUNITIVE, "
                    "OR CONSEQUENTIAL DAMAGES ARISING OUT OF THIS AGREEMENT."
                )
                clause.is_standard = False
                return

        # 2. Indemnification
        elif clause.clause_type == ClauseType.INDEMNIFICATION:
            is_one_sided = ("customer shall indemnify" in text_lower or "client shall indemnify" in text_lower) and \
                           ("provider shall indemnify" not in text_lower and "vendor shall indemnify" not in text_lower)
            if is_one_sided:
                clause.risk_level = RISK_HIGH
                clause.risk_rationale = "One-sided indemnification obligation without reciprocal counterparty protection."
                clause.suggested_redline = (
                    "Each party shall mutually defend, indemnify, and hold harmless the other party "
                    "from third-party claims arising from gross negligence, willful misconduct, or IP infringement."
                )
                clause.is_standard = False
                return

            if "gross negligence" not in text_lower and "willful misconduct" not in text_lower and "unlimited" in text_lower:
                clause.risk_level = RISK_HIGH
                clause.risk_rationale = "Broad indemnification without standard carve-outs for ordinary negligence."
                clause.is_standard = False
                return

        # 3. Termination
        elif clause.clause_type == ClauseType.TERMINATION:
            if re.search(r"notice\s+of\s+(?:less\s+than\s+15|7|immediate|zero)\s+days", text_lower) or "terminate immediately without cause" in text_lower:
                clause.risk_level = RISK_MEDIUM
                clause.risk_rationale = "Unreasonable immediate or short notice termination period exposes business continuity."
                clause.suggested_redline = "Either party may terminate for convenience upon at least thirty (30) days prior written notice."
                clause.is_standard = False
                return

        # 4. Non-Compete
        elif clause.clause_type == ClauseType.NON_COMPETE:
            if re.search(r"(?:two|three|five|2|3|5)\s+years", text_lower) or "worldwide" in text_lower:
                clause.risk_level = RISK_HIGH
                clause.risk_rationale = "Overbroad non-compete duration or geographic territory may be legally unenforceable or stifle business."
                clause.suggested_redline = (
                    "Non-solicitation shall be limited strictly to direct solicitation of active employees "
                    "for a period not exceeding twelve (12) months following termination."
                )
                clause.is_standard = False
                return

        # 5. Governing Law
        elif clause.clause_type == ClauseType.GOVERNING_LAW:
            favorable_jurisdictions = ["delaware", "new york", "california", "england", "texas", "washington"]
            if not any(j in text_lower for j in favorable_jurisdictions):
                clause.risk_level = RISK_MEDIUM
                clause.risk_rationale = f"Non-standard governing jurisdiction specified in contract."
                clause.suggested_redline = "This Agreement shall be governed by the laws of the State of Delaware, USA."
                clause.is_standard = False
                return

        clause.risk_level = RISK_LOW
        clause.is_standard = True
