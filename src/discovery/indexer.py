"""Inverted search index across corporate legal agreements repository."""

import re
from typing import Dict, List, Set, Tuple
from pydantic import BaseModel
from src.models.contract import ContractAgreement


class IndexedContractSection(BaseModel):
    """An indexed contract clause or section."""
    agreement_id: str
    title: str
    counterparty: str
    contract_type: str
    status: str
    governing_law: str
    financial_value: float
    section_title: str
    start_line: int
    end_line: int
    content: str
    tokens: Set[str]


class ContractIndexer:
    """Builds and searches inverted indices across legal agreements."""

    TOKEN_CLEAN = re.compile(r"[^a-zA-Z0-9_\-\$]")

    def __init__(self):
        self.sections: List[IndexedContractSection] = []
        self.inverted_index: Dict[str, List[int]] = {}

    def index_agreements(self, agreements: List[ContractAgreement]) -> None:
        """Index a collection of agreements."""
        self.sections.clear()
        self.inverted_index.clear()

        for agr in agreements:
            # If clauses were extracted, index them; else index lines/paragraphs
            if agr.extracted_clauses:
                for c in agr.extracted_clauses:
                    meta_text = f"{agr.metadata.title} {agr.metadata.counterparty} {agr.metadata.contract_type} {agr.metadata.governing_law} {c.title} {c.text}"
                    tokens = self._tokenize(meta_text)
                    sec_idx = len(self.sections)

                    item = IndexedContractSection(
                        agreement_id=agr.metadata.agreement_id,
                        title=agr.metadata.title,
                        counterparty=agr.metadata.counterparty,
                        contract_type=agr.metadata.contract_type,
                        status=agr.metadata.status,
                        governing_law=agr.metadata.governing_law,
                        financial_value=agr.metadata.financial_value,
                        section_title=c.title,
                        start_line=c.start_line,
                        end_line=c.end_line,
                        content=c.text,
                        tokens=tokens,
                    )
                    self.sections.append(item)

                    for t in tokens:
                        self.inverted_index.setdefault(t, []).append(sec_idx)
            else:
                # Index entire agreement body
                tokens = self._tokenize(f"{agr.metadata.title} {agr.metadata.counterparty} {agr.body_markdown}")
                sec_idx = len(self.sections)
                item = IndexedContractSection(
                    agreement_id=agr.metadata.agreement_id,
                    title=agr.metadata.title,
                    counterparty=agr.metadata.counterparty,
                    contract_type=agr.metadata.contract_type,
                    status=agr.metadata.status,
                    governing_law=agr.metadata.governing_law,
                    financial_value=agr.metadata.financial_value,
                    section_title="Full Document",
                    start_line=1,
                    end_line=len(agr.body_markdown.splitlines()),
                    content=agr.body_markdown[:500],
                    tokens=tokens,
                )
                self.sections.append(item)
                for t in tokens:
                    self.inverted_index.setdefault(t, []).append(sec_idx)

    def search(self, query: str, top_k: int = 5) -> List[Tuple[IndexedContractSection, float]]:
        """Search repository by keywords, returning ranked sections with relevance score."""
        q_tokens = self._tokenize(query)
        if not q_tokens:
            return []

        scores: Dict[int, float] = {}

        for token in q_tokens:
            matching_indices = self.inverted_index.get(token, [])
            for idx in matching_indices:
                scores[idx] = scores.get(idx, 0.0) + 1.0
                # Boost if token appears in section title
                sec = self.sections[idx]
                if token in sec.section_title.lower() or token in sec.contract_type.lower():
                    scores[idx] += 1.5

        sorted_results = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [(self.sections[idx], score) for idx, score in sorted_results[:top_k]]

    def _tokenize(self, text: str) -> Set[str]:
        words = self.TOKEN_CLEAN.sub(" ", text.lower()).split()
        return {w for w in words if len(w) > 1}
