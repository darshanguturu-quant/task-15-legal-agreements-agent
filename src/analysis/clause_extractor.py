"""Clause extraction engine identifying legal clauses and their exact line spans."""

import re
from typing import List, Tuple
from src.models.clause import ClauseType, ExtractedClause
from src.config import RISK_LOW


class ClauseExtractor:
    """Parses markdown contract documents into discrete, classified legal clauses."""

    CLAUSE_KEYWORDS = [
        (ClauseType.LIMITATION_OF_LIABILITY, [
            r"limitation\s+of\s+liability", r"liability\s+cap", r"damages\s+exclusion",
            r"consequential\s+damages", r"indirect\s+damages", r"aggregate\s+liability"
        ]),
        (ClauseType.INDEMNIFICATION, [
            r"indemnif", r"hold\s+harmless", r"defense\s+of\s+claims", r"indemnitee"
        ]),
        (ClauseType.CONFIDENTIALITY, [
            r"confidential", r"non-disclosure", r"proprietary\s+information", r"trade\s+secret"
        ]),
        (ClauseType.TERMINATION, [
            r"termination", r"term\s+and\s+termination", r"early\s+termination",
            r"expiration", r"survival"
        ]),
        (ClauseType.GOVERNING_LAW, [
            r"governing\s+law", r"jurisdiction", r"choice\s+of\s+law", r"venue", r"dispute\s+resolution"
        ]),
        (ClauseType.NON_COMPETE, [
            r"non-compete", r"non-solicitation", r"restrictive\s+covenant", r"exclusivity"
        ]),
        (ClauseType.PAYMENT_TERMS, [
            r"payment\s+terms", r"fees", r"invoicing", r"compensation", r"taxes", r"late\s+payment"
        ]),
        (ClauseType.WARRANTY, [
            r"warranty", r"warranties", r"disclaimer", r"as\s+is", r"performance\s+standard"
        ]),
        (ClauseType.INTELLECTUAL_PROPERTY, [
            r"intellectual\s+property", r"ip\s+ownership", r"work\s+made\s+for\s+hire",
            r"inventions", r"proprietary\s+rights"
        ]),
    ]

    def extract_clauses(self, contract_text: str) -> List[ExtractedClause]:
        """Extract structured clauses from contract text with line coordinates."""
        lines = contract_text.splitlines()
        clauses: List[ExtractedClause] = []

        curr_title = "Preamble"
        curr_type = ClauseType.OTHER
        curr_start = 1
        curr_lines: List[str] = []

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()

            # Check if line is a markdown section heading (e.g. ## 5. Limitation of Liability)
            if stripped.startswith("#"):
                match = re.match(r"^#+\s*(?:\d+[\.\)]\s*)?(.+)$", stripped)
                if match:
                    # Save previous section if it has content
                    if curr_lines:
                        body_text = "\n".join(curr_lines).strip()
                        if len(body_text) > 20:
                            clauses.append(ExtractedClause(
                                clause_type=curr_type,
                                title=curr_title,
                                text=body_text,
                                start_line=curr_start,
                                end_line=idx - 1,
                                is_standard=True,
                                risk_level=RISK_LOW,
                            ))

                    curr_title = match.group(1).strip()
                    curr_type = self._classify_clause(curr_title)
                    curr_start = idx
                    curr_lines = [line]
                    continue

            curr_lines.append(line)

        # Close final clause
        if curr_lines:
            body_text = "\n".join(curr_lines).strip()
            if len(body_text) > 20:
                clauses.append(ExtractedClause(
                    clause_type=curr_type,
                    title=curr_title,
                    text=body_text,
                    start_line=curr_start,
                    end_line=len(lines),
                    is_standard=True,
                    risk_level=RISK_LOW,
                ))

        # Secondary pass: if only 1 large clause was extracted, attempt paragraph split
        if len(clauses) <= 1:
            clauses = self._extract_by_paragraphs(lines)

        return clauses

    def _classify_clause(self, text: str) -> ClauseType:
        """Classify a title or clause excerpt into ClauseType."""
        lower = text.lower()
        for ctype, patterns in self.CLAUSE_KEYWORDS:
            for p in patterns:
                if re.search(p, lower):
                    return ctype
        return ClauseType.OTHER

    def _extract_by_paragraphs(self, lines: List[str]) -> List[ExtractedClause]:
        """Fallback paragraph-level extraction."""
        clauses = []
        start = 1
        buf = []

        for idx, line in enumerate(lines, start=1):
            if not line.strip() and buf:
                text = "\n".join(buf).strip()
                if len(text) > 30:
                    ctype = self._classify_clause(text)
                    clauses.append(ExtractedClause(
                        clause_type=ctype,
                        title=f"Section {len(clauses)+1}",
                        text=text,
                        start_line=start,
                        end_line=idx - 1,
                        is_standard=True,
                        risk_level=RISK_LOW,
                    ))
                buf = []
                start = idx + 1
            else:
                buf.append(line)

        if buf:
            text = "\n".join(buf).strip()
            if len(text) > 30:
                clauses.append(ExtractedClause(
                    clause_type=self._classify_clause(text),
                    title=f"Section {len(clauses)+1}",
                    text=text,
                    start_line=start,
                    end_line=len(lines),
                    is_standard=True,
                    risk_level=RISK_LOW,
                ))

        return clauses
