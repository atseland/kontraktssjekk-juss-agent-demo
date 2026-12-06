"""SearchBackend mot OpenSearch-indeksen `ledd`: BM25 og kNN som to spørringer, slått sammen med RRF.

- BM25: `match` på `tekst` (norwegian analyzer). Begrepene gir et løft (`should` på `begreper`),
  ikke et filter: som filter kunne søket bare finne de ~90 leddene som alt er koblet til et begrep,
  og det gir begrepssteget i retrieveren allerede.
- kNN: spørringen embeddes via Opper (`/v3/compat/embeddings`, modell `modeller.embedding`). Rause
  k (minst 100): ingest så at en veldig liten k bommet på et dokument som finnes.
- `lover` (LovId-er) er et hardt filter i begge, som prefiks på `id` (indeksen har bare `lov_kort`).
- Sammenslåing: Reciprocal Rank Fusion (1 / (60 + plass)) gjort her i koden, så `kilder` kan si hvilket
  ben treffet kom fra. OpenSearch sin `hybrid`-spørring krever en søkepipeline (skriving til klyngen).
"""
from __future__ import annotations

from collections import OrderedDict

import httpx

from config import innstillinger
from retrieval.konstanter import INDEKS
from retrieval.ledd import ledd_fra_indeks
from retrieval.opper import OpperHttp
from schema.python.kontrakt import Kandidat

RRF_K = 60
MIN_K = 100


class OpenSearchSok:
    """Hybrid BM25 + kNN mot OpenSearch. Lat: kobler seg ikke opp før første `sok`."""

    def __init__(self, *, url: str | None = None, opper: OpperHttp | None = None, modell: str | None = None,
                 transport: httpx.BaseTransport | None = None, cache_storrelse: int = 256) -> None:
        oppsett = innstillinger()
        self._url = url or oppsett["tjenester"]["opensearch_url"]
        self.opper = opper or OpperHttp()
        self.modell = modell or oppsett["modeller"]["embedding"]
        self._transport = transport
        self._http: httpx.Client | None = None
        self._vektorer: OrderedDict[str, list[float]] = OrderedDict()
        self._cache_storrelse = cache_storrelse

    # --- SearchBackend ------------------------------------------------------------------------

    def sok(self, tekst: str, begreper: list[str], lover: list[str], k: int) -> list[Kandidat]:
        n = max(k, MIN_K)
        filtre = [{"bool": {"should": [{"prefix": {"id": f"{lov}/"}} for lov in lover],
                            "minimum_should_match": 1}}] if lover else []
        bm25 = self._sok({"size": n, "_source": {"excludes": ["vektor"]}, "query": {"bool": {
            "must": [{"match": {"tekst": tekst}}],
            "should": [{"terms": {"begreper": list(begreper), "boost": 2.0}}] if begreper else [],
            "filter": filtre}}})
        knn_klausul = {"vector": self.embedding(tekst), "k": n}
        if filtre:
            knn_klausul["filter"] = {"bool": {"filter": filtre}}
        knn = self._sok({"size": n, "_source": {"excludes": ["vektor"]},
                         "query": {"knn": {"vektor": knn_klausul}}})

        score: dict[str, float] = {}
        kilder: dict[str, list[str]] = {}
        dokumenter: dict[str, dict] = {}
        for navn, treff in (("bm25", bm25), ("knn", knn)):
            for plass, t in enumerate(treff, start=1):
                i = t["_source"]["id"]
                dokumenter.setdefault(i, t["_source"])
                score[i] = score.get(i, 0.0) + 1.0 / (RRF_K + plass)
                kilder.setdefault(i, []).append(navn)
        valgte = set(begreper)
        ut = []
        for i in sorted(score, key=lambda x: -score[x])[:k]:
            kilde = ([] if not valgte & set(dokumenter[i].get("begreper") or []) else ["begrep"]) + kilder[i]
            ut.append(Kandidat(ledd=ledd_fra_indeks(dokumenter[i]), kilder=kilde, score=score[i]))
        return ut

    # --- hjelpere -----------------------------------------------------------------------------

    def embedding(self, tekst: str) -> list[float]:
        """Vektoren for teksten. Caches i minnet for prosessen (LRU)."""
        if (v := self._vektorer.get(tekst)) is not None:
            self._vektorer.move_to_end(tekst)
            return v
        svar = self.opper.post("/v3/compat/embeddings", {"model": self.modell, "input": [tekst]})
        v = svar["data"][0]["embedding"]
        self._vektorer[tekst] = v
        if len(self._vektorer) > self._cache_storrelse:
            self._vektorer.popitem(last=False)
        return v

    def _sok(self, kropp: dict) -> list[dict]:
        if self._http is None:
            self._http = httpx.Client(base_url=self._url, transport=self._transport, timeout=10.0)
        r = self._http.post(f"/{INDEKS}/_search", json=kropp)
        if r.status_code != 200:
            raise RuntimeError(f"OpenSearch svarte {r.status_code}: {r.text[:300]}")
        return r.json()["hits"]["hits"]
