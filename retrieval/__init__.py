"""retrieval/: kandidatledd for en klausul fra OpenSearch, Neo4j og Postgres, rerangert via Opper.

Kontrakt: SearchBackend, GraphStore, Reranker og Retriever i contracts/protocols.py, port G7.
Se retrieval/README.md.
"""
from retrieval.falsk import FalskGraf, FalskReranker, FalskRetriever, FalskSok
from retrieval.graf import Neo4jGraf
from retrieval.konstanter import MAKS_KANDIDATER, NEO4J_RELASJONER, OPENSEARCH_INDEKS, POOL
from retrieval.ledd import hent_ledd, hent_ledd_mange
from retrieval.opper import Kostnadsteller, OpperHttp
from retrieval.rerank import OpperReranker
from retrieval.retriever import Kandidatretriever, lag_ekte_retriever, lag_retriever
from retrieval.sok import OpenSearchSok

KONTRAKT_IMPLEMENTASJONER = {
    "SearchBackend": [OpenSearchSok, FalskSok],
    "GraphStore": [Neo4jGraf, FalskGraf],
    "Reranker": [OpperReranker, FalskReranker],
    "Retriever": [lag_ekte_retriever, FalskRetriever],
}

__all__ = [
    "KONTRAKT_IMPLEMENTASJONER",
    "MAKS_KANDIDATER",
    "NEO4J_RELASJONER",
    "OPENSEARCH_INDEKS",
    "POOL",
    "FalskGraf",
    "FalskReranker",
    "FalskRetriever",
    "FalskSok",
    "Kandidatretriever",
    "Kostnadsteller",
    "Neo4jGraf",
    "OpenSearchSok",
    "OpperHttp",
    "OpperReranker",
    "hent_ledd",
    "hent_ledd_mange",
    "lag_ekte_retriever",
    "lag_retriever",
]
