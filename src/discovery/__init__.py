"""Contract obligation discovery and grounded legal Q&A assistant."""

from src.discovery.indexer import ContractIndexer, IndexedContractSection
from src.discovery.query_agent import ObligationQueryAgent

__all__ = [
    "ContractIndexer",
    "IndexedContractSection",
    "ObligationQueryAgent",
]
