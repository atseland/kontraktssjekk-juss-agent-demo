"""Reranker mot Opper `/v3/rerank` (modell `modeller.rerank`, bge-reranker-v2-m3).

Hvert ledd sendes som «{lov_kort} § {paragraf} ({ledd_nr}): {tekst}», så modellen ser hvor teksten står.
Svaret er `results: [{index, relevance_score}]`; kostnaden kommer i `x-generation-cost`.
`score` på kandidaten blir relevance_score fra modellen.
"""
from __future__ import annotations

from config import innstillinger
from retrieval.opper import OpperHttp
from schema.python.kontrakt import Kandidat


def dokumenttekst(k: Kandidat) -> str:
    leddet = k.ledd
    return f"{leddet.lov_kort} § {leddet.paragraf} ({leddet.ledd_nr}): {leddet.tekst}"


class OpperReranker:
    """Reranker via Opper. Lat: henter nøkkelen først ved første kall."""

    def __init__(self, *, opper: OpperHttp | None = None, modell: str | None = None) -> None:
        self.opper = opper or OpperHttp()
        self.modell = modell or innstillinger()["modeller"]["rerank"]

    def rerank(self, sporring: str, kandidater: list[Kandidat], topp: int = 30) -> list[Kandidat]:
        if not kandidater or topp <= 0:
            return []
        svar = self.opper.post("/v3/rerank", {"model": self.modell, "query": sporring,
                                              "documents": [dokumenttekst(k) for k in kandidater],
                                              "top_n": min(topp, len(kandidater))})
        resultater = sorted(svar["results"], key=lambda r: -r["relevance_score"])[:topp]
        return [kandidater[r["index"]].model_copy(update={"score": float(r["relevance_score"])})
                for r in resultater]
