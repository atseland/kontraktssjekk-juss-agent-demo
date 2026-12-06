"""MIDLERTIDIG Retriever til retrieval/ er ferdig: BM25 i OpenSearch pluss begrepsoppslag i Postgres.

Ingen kNN, ingen grafutvidelse og ingen reranker. Brukes bare når retrieval/ ikke eksporterer en
ferdig Retriever (se review.worker.lag_retriever). Skal slettes når retrieval/ er på plass.
"""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)


class MidlertidigBM25Retriever:
    def __init__(self, opensearch_url: str, lager: Any, maks: int = 20) -> None:
        from opensearchpy import OpenSearch

        self._os = OpenSearch(opensearch_url, timeout=15, pool_maxsize=16)
        self._lager = lager
        self._maks = maks

    def finn_kandidater(self, klausul, begreper: list[str], maks: int = 30) -> list:
        from review.typer import Kandidat, Ledd

        maks = min(maks, self._maks)
        sporring = {"size": maks, "_source": ["id"], "query": {"bool": {"should": [
            {"match": {"tekst": {"query": klausul.tekst[:2000]}}},
            {"terms": {"begreper": list(begreper), "boost": 3.0}},
        ]}}}
        treff = self._os.search(index="ledd", body=sporring)["hits"]["hits"]
        ut, sett = [], set()
        for h in treff:
            lid = h["_source"]["id"]
            if lid in sett:
                continue
            rad = self._lager.hent_ledd(lid)
            if rad is None:
                continue
            sett.add(lid)
            kilder = ["bm25"] + (["begrep"] if set(rad.get("begreper") or []) & set(begreper) else [])
            ut.append(Kandidat(ledd=Ledd.model_validate(rad), kilder=kilder, score=float(h["_score"])))
        return ut[:maks]
