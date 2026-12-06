"""Konstantene i kontrakten for G7 (contracts/lagring.yaml, tests/porter/test_g7_retrieval_lagre.py).

OPENSEARCH_INDEKS er en kopi av ingest.last.indeks_definisjon(): retrieval kan ikke importere
ingest (port G0). tests/retrieval/test_integrasjon.py sammenligner kopien med den levende indeksen.
"""
from __future__ import annotations

INDEKS = "ledd"
DIMENSJON = 1024

# Indeksdefinisjonen ingest oppretter, uten `_meta` (den sier hvilken embeddingmodell som ble brukt
# og settes av ingest ved lasting).
OPENSEARCH_INDEKS: dict = {
    "settings": {"index": {"knn": True, "number_of_shards": 1, "number_of_replicas": 0}},
    "mappings": {
        "properties": {
            "id": {"type": "keyword"},
            "lov_kort": {"type": "keyword"},
            "paragraf": {"type": "keyword"},
            "begreper": {"type": "keyword"},
            "tekst": {"type": "text", "analyzer": "norwegian"},
            "vektor": {"type": "knn_vector", "dimension": DIMENSJON,
                       "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"}},
        },
    },
}

# Høyst så mange kandidater ut av retrieveren (≤ 32, grensen for spørsmål per Jev-forespørsel).
MAKS_KANDIDATER = 30

# Størrelsen på kandidatmengden før reranking (docs/kontrakter.md §4: «begrep + søk + graf (60) → rerank (30)»).
POOL = 60

# Relasjonstypene i Neo4j som retrieval spør etter.
NEO4J_RELASJONER = ("HENVISER_TIL", "REGULERER", "BREDERE", "HAR")
