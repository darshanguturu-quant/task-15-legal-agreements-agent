"""Grounded legal Q&A and obligation extraction assistant."""

import re
from typing import Any, Dict, List, Optional
from src.discovery.indexer import ContractIndexer, IndexedContractSection


class ObligationQueryAgent:
    """Answers developer, legal, and finance queries grounded strictly in agreement text."""

    def __init__(self, indexer: ContractIndexer):
        self.indexer = indexer

    def query(self, question: str) -> Dict[str, Any]:
        """Execute a grounded query across indexed contracts and return structured answer."""
        results = self.indexer.search(question, top_k=3)

        if not results:
            return {
                "query": question,
                "found": False,
                "citation": "None",
                "answer": f"No relevant legal clauses found matching query '{question}'.",
                "relevant_excerpt": "",
                "agreement_id": "",
            }

        best_sec, score = results[0]

        # Extract specific answer pattern based on query intent
        q_lower = question.lower()
        extracted_fact = ""

        if "liability" in q_lower or "cap" in q_lower:
            match = re.search(r"(?:limited\s+to|shall\s+exceed|not\s+exceed)\s+([\$0-9,\s]+|\w+\s+\w+)", best_sec.content, re.IGNORECASE)
            if match:
                extracted_fact = f"Liability Cap is specified as: **{match.group(1).strip()}**"
        elif "term" in q_lower or "period" in q_lower or "duration" in q_lower:
            match = re.search(r"period\s+of\s+([a-zA-Z0-9\s\(\)]+years?|\d+\s+months?)", best_sec.content, re.IGNORECASE)
            if match:
                extracted_fact = f"Contract duration/term is specified as: **{match.group(1).strip()}**"
        elif "law" in q_lower or "jurisdiction" in q_lower:
            match = re.search(r"laws\s+of\s+(?:the\s+State\s+of\s+)?([a-zA-Z\s,]+)[\.,]", best_sec.content, re.IGNORECASE)
            if match:
                extracted_fact = f"Governing Jurisdiction is: **{match.group(1).strip()}**"
        elif "pay" in q_lower or "fee" in q_lower or "compensation" in q_lower:
            match = re.search(r"(\$[\d,]+(?:\.\d{2})?|\d+\s+days)", best_sec.content)
            if match:
                extracted_fact = f"Financial terms/payment condition: **{match.group(1).strip()}**"

        if not extracted_fact:
            extracted_fact = f"Relevant clause '{best_sec.section_title}' addresses this topic in {best_sec.contract_type} with {best_sec.counterparty}."

        citation = f"{best_sec.agreement_id} - '{best_sec.section_title}' (L{best_sec.start_line}-L{best_sec.end_line})"

        full_answer = (
            f"Based on agreement **{best_sec.title}** ({best_sec.agreement_id}) with **{best_sec.counterparty}**:\n\n"
            f"- {extracted_fact}\n"
            f"- Current Contract Status: `{best_sec.status}`\n"
            f"- Governing Law: `{best_sec.governing_law}`"
        )

        return {
            "query": question,
            "found": True,
            "citation": citation,
            "answer": full_answer,
            "relevant_excerpt": best_sec.content[:300] + ("..." if len(best_sec.content) > 300 else ""),
            "agreement_id": best_sec.agreement_id,
        }
