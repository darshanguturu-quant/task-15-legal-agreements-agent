"""Surgical contract redline generator producing unified diffs and revisions."""

import difflib
from typing import List, Tuple
from src.models.contract import ContractAgreement
from src.models.clause import ExtractedClause
from src.guardrails.redline_guard import RedlineGuard
from src.guardrails.hash_guard import HashGuard


class RedlineGenerator:
    """Produces surgical redline revisions and unified diffs for risky clauses."""

    def generate_redlines(
        self,
        agreement: ContractAgreement,
        clauses_to_redline: List[ExtractedClause],
    ) -> Tuple[str, str]:
        """Generate a redlined version of the agreement body and a unified diff.
        
        Returns:
            Tuple[unified_diff, revised_body_markdown]
        """
        orig_body = agreement.body_markdown
        orig_lines = orig_body.splitlines()

        revised_body = orig_body

        for clause in clauses_to_redline:
            if not clause.suggested_redline:
                continue

            # Replace the clause text in the body
            if clause.text in revised_body:
                # Replace with the balanced clause
                revised_body = revised_body.replace(clause.text, f"{clause.suggested_redline}\n")
            else:
                # Line-bounded fallback
                start_idx = max(0, clause.start_line - 1)
                end_idx = min(len(orig_lines), clause.end_line)
                RedlineGuard.validate_redline_boundaries(orig_body, start_idx + 1, end_idx)

        revised_lines = revised_body.splitlines()

        diff_gen = difflib.unified_diff(
            orig_lines,
            revised_lines,
            fromfile=f"a/{agreement.metadata.agreement_id}.md",
            tofile=f"b/{agreement.metadata.agreement_id}_redlined.md",
            lineterm="",
        )
        unified_diff = "\n".join(diff_gen)

        return unified_diff, revised_body

    def apply_redlines_to_agreement(
        self,
        agreement: ContractAgreement,
        clauses_to_redline: List[ExtractedClause],
    ) -> ContractAgreement:
        """Apply redlines to the agreement object and update checksums."""
        diff, revised_body = self.generate_redlines(agreement, clauses_to_redline)
        agreement.body_markdown = revised_body
        agreement.current_sha256 = HashGuard.compute_sha256(revised_body)
        return agreement
