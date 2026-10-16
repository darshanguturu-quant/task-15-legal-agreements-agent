"""Tests for contract inverted index and grounded Q&A agent."""

from src.config import CONTRACT_TYPE_NDA, CONTRACT_TYPE_MSA
from src.analysis.clause_extractor import ClauseExtractor
from src.discovery.indexer import ContractIndexer
from src.discovery.query_agent import ObligationQueryAgent


def test_contract_indexer_and_search(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    agr1 = tm.render_contract(CONTRACT_TYPE_NDA, {"COUNTERPARTY": "Beta BioCorp"}, sample_signers)
    agr2 = tm.render_contract(CONTRACT_TYPE_MSA, {"COUNTERPARTY": "Zenith Cloud", "FINANCIAL_VALUE": "90000.0"}, sample_signers)

    extractor = ClauseExtractor()
    agr1.extracted_clauses = extractor.extract_clauses(agr1.body_markdown)
    agr2.extracted_clauses = extractor.extract_clauses(agr2.body_markdown)

    indexer = ContractIndexer()
    indexer.index_agreements([agr1, agr2])

    assert len(indexer.sections) >= 5
    assert len(indexer.inverted_index) > 10

    # Search for "liability"
    res = indexer.search("liability cap", top_k=2)
    assert len(res) > 0
    top_sec, score = res[0]
    assert score > 0
    assert "liability" in top_sec.section_title.lower() or "liability" in top_sec.content.lower()


def test_obligation_query_agent_grounded_answer(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    agr = tm.render_contract(CONTRACT_TYPE_MSA, {"COUNTERPARTY": "Zenith Cloud", "FINANCIAL_VALUE": "90000.0"}, sample_signers)

    extractor = ClauseExtractor()
    agr.extracted_clauses = extractor.extract_clauses(agr.body_markdown)

    indexer = ContractIndexer()
    indexer.index_agreements([agr])

    agent = ObligationQueryAgent(indexer)
    ans = agent.query("What is our liability cap with Zenith Cloud?")

    assert ans["found"] is True
    assert "Zenith Cloud" in ans["answer"]
    assert "AGR-" in ans["citation"]
    assert ans["agreement_id"] == agr.metadata.agreement_id
