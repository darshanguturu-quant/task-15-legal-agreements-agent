"""Redline integrity guard preventing unlawful or destructive contract edits."""

from typing import List
from src.models.clause import ExtractedClause, ClauseType


class RedlineValidationError(Exception):
    """Raised when an invalid redline modification is proposed."""
    pass


class RedlineGuard:
    """Enforces non-destructive redlining and preservation of fundamental clauses."""

    PROTECTED_CLAUSES = {
        ClauseType.GOVERNING_LAW,
        ClauseType.CONFIDENTIALITY,
        ClauseType.LIMITATION_OF_LIABILITY,
    }

    @classmethod
    def validate_redline_boundaries(cls, original_text: str, start_line: int, end_line: int) -> None:
        """Ensure line ranges exist and are valid within the document."""
        lines = original_text.splitlines()
        total_lines = len(lines)
        if start_line < 1 or end_line > total_lines or start_line > end_line:
            raise RedlineValidationError(
                f"Invalid redline line bounds: L{start_line}-L{end_line} (document has {total_lines} lines)."
            )

    @classmethod
    def validate_clause_preservation(cls, clauses_before: List[ExtractedClause], clauses_after: List[ExtractedClause]) -> None:
        """Ensure critical legal protections are not deleted completely."""
        types_after = {c.clause_type for c in clauses_after}
        for pc in cls.PROTECTED_CLAUSES:
            had_pc = any(c.clause_type == pc for c in clauses_before)
            if had_pc and pc not in types_after:
                raise RedlineValidationError(
                    f"Redline rejected: Mandatory protective clause '{pc.value}' was entirely removed."
                )
