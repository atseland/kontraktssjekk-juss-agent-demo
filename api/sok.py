"""Søk i lovteksten for POST /sok. Grensesnittet `Sokemotor` skal kobles til retrieval/.

MIDLERTIDIG: `OpenSearchBm25Sok` gjør bare BM25 mot OpenSearch-indeksen `ledd`. Det er ikke
hybridsøket i retrieval/ (begrep, kNN, graf og reranker), og OpenSearch (`os`) står ikke i
api sin `kan_kalle` i docs/moduler.yaml. Bytt til retrieval/ når den er ferdig, og slett denne klassen.
"""
from __future__ import annotations

import logging
from typing import Protocol

import httpx

from .ledd import Leddkilde
from .modeller import Kandidat

log = logging.getLogger("api.sok")

K_STANDARD = 10
K_MAKS = 50


class Sokemotor(Protocol):
    async def sok(self, tekst: str, lover: list[str] | None, k: int) -> list[Kandidat]: ...


class OpenSearchBm25Sok:
    """MIDLERTIDIG BM25-søk. Treffene hentes fra Postgres, som er fasit for leddene."""

    def __init__(self, opensearch_url: str, leddkilde: Leddkilde, indeks: str = "ledd",
                 transport: httpx.AsyncBaseTransport | None = None):
        self.url = opensearch_url.rstrip("/")
        self.indeks = indeks
        self.leddkilde = leddkilde
        self._transport = transport

    async def sok(self, tekst: str, lover: list[str] | None, k: int) -> list[Kandidat]:
        sporring: dict = {"bool": {"must": [{"match": {"tekst": tekst}}]}}
        if lover:
            # Ledd-ID-en begynner med lov-ID-en: LOV-1997-06-13-43/§18/2.
            sporring["bool"]["filter"] = [{"bool": {"should": [{"prefix": {"id": f"{lov}/"}} for lov in lover],
                                                    "minimum_should_match": 1}}]
        async with httpx.AsyncClient(transport=self._transport, timeout=10) as klient:
            svar = await klient.post(f"{self.url}/{self.indeks}/_search",
                                     json={"size": k, "query": sporring, "_source": ["id"]})
        if svar.status_code >= 400:
            log.error("OpenSearch svarte %s: %s", svar.status_code, svar.text[:500])
            svar.raise_for_status()
        treff = [(t["_source"]["id"], float(t["_score"])) for t in svar.json()["hits"]["hits"]]
        ledd = await self.leddkilde.hent_mange([i for i, _ in treff])
        manglende = [i for i, _ in treff if i not in ledd]
        if manglende:
            log.warning("Ledd i OpenSearch som ikke finnes i Postgres: %s", manglende)
        return [Kandidat(ledd=ledd[i], kilder=["bm25"], score=s) for i, s in treff if i in ledd]
