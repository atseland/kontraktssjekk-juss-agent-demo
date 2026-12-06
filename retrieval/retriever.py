"""Retriever: begrep + søk + graf (inntil 60) → rerank → topp `maks` (≤ 30). docs/kontrakter.md §4.

Rekkefølgen i kandidatmengden før reranking (den kuttes ved POOL = 60):
1. ledd koblet til begrepene (GraphStore.ledd_for_begrep), kilde «begrep»
2. de beste søketreffene (SearchBackend.sok, inntil SOK_FORST), kilde «bm25»/«knn»
3. naboer via HENVISER_TIL fra begrepsleddene og de beste søketreffene, kilde «graf» med graf_sti
4. resten av søketreffene
Et ledd som kommer fra flere steder, får alle kildene. Reranker bestemmer rekkefølgen ut, og
retrieveren kutter selv ved `maks`, uansett hva reranker gir.
"""
from __future__ import annotations

from collections.abc import Callable

from retrieval.konstanter import MAKS_KANDIDATER, POOL
from schema.python.kontrakt import Kandidat, Klausul, Ledd

SOK_FORST = 40      # søketreff som går foran grafnaboene
GRAF_FRO = 8        # så mange av de beste søketreffene utvides i grafen (i tillegg til begrepsleddene)
KILDE_ORDEN = ("begrep", "bm25", "knn", "graf")


def sporring_for(klausul: Klausul) -> str:
    """Teksten det søkes og rerankes på: overskrift og klausultekst."""
    return f"{klausul.overskrift}\n{klausul.tekst}" if klausul.overskrift else klausul.tekst


def _verdi(x) -> str:
    return getattr(x, "value", x)


class Kandidatretriever:
    """Retriever satt sammen av en SearchBackend, en GraphStore og en Reranker.

    `lover` (LovId-er) avgrenser søk og begrepsoppslag; tom betyr alle lovene i lagrene.
    `ledd_oppslag(ider) -> {id: Ledd}` henter ledd som bare grafen kjenner (standard: Postgres).
    """

    def __init__(self, sok, graf, rerank, *, lover: list[str] | None = None,
                 ledd_oppslag: Callable[[list[str]], dict[str, Ledd]] | None = None) -> None:
        self.sok = sok
        self.graf = graf
        self.rerank = rerank
        self.lover = list(lover or [])
        self._ledd_oppslag = ledd_oppslag
        self.kostnad = None  # Kostnadsteller når Opper brukes (lag_ekte_retriever)

    def _slaa_opp(self, ider: list[str]) -> dict[str, Ledd]:
        if not ider:
            return {}
        if self._ledd_oppslag is None:
            from retrieval.ledd import hent_ledd_mange

            self._ledd_oppslag = hent_ledd_mange
        return self._ledd_oppslag(ider)

    def finn_kandidater(self, klausul: Klausul, begreper: list[str], maks: int = 30) -> list[Kandidat]:
        maks = min(maks, MAKS_KANDIDATER)
        if maks <= 0:
            return []
        sporring = sporring_for(klausul)
        begrep_ider = self.graf.ledd_for_begrep(list(begreper), self.lover)
        treff = self.sok.sok(sporring, list(begreper), self.lover, POOL)

        ledd: dict[str, Ledd] = {}
        kilder: dict[str, list[str]] = {}
        stier: dict[str, list[str]] = {}
        score: dict[str, float] = {}

        def legg_til(i: str, nye: list[str]) -> None:
            if i not in kilder and len(kilder) >= POOL:
                return
            kilder.setdefault(i, [])
            for k in nye:
                if k not in kilder[i]:
                    kilder[i].append(k)

        for i in begrep_ider:
            legg_til(i, ["begrep"])
        for t in treff:
            ledd.setdefault(t.ledd.id, t.ledd)
            score[t.ledd.id] = max(score.get(t.ledd.id, 0.0), t.score)
        for t in treff[:SOK_FORST]:
            legg_til(t.ledd.id, [_verdi(k) for k in t.kilder])

        fro = list(dict.fromkeys(begrep_ider + [t.ledd.id for t in treff[:GRAF_FRO]]))
        for i, sti in self.graf.utvid(fro, ["HENVISER_TIL"], 1):
            legg_til(i, ["graf"])
            if i in kilder and "graf" in kilder[i]:
                stier.setdefault(i, list(sti))
        for t in treff[SOK_FORST:]:
            legg_til(t.ledd.id, [_verdi(k) for k in t.kilder])

        ledd.update(self._slaa_opp([i for i in kilder if i not in ledd]))
        if mangler := [i for i in kilder if i not in ledd]:
            # Grafen kjenner ledd som Postgres ikke har: lagrene er ute av takt (kjør ingest på nytt).
            raise LookupError(f"Ledd fra grafen finnes ikke i Postgres: {mangler[:5]}")
        pool = [Kandidat(ledd=ledd[i], kilder=sorted(kilder[i], key=KILDE_ORDEN.index), score=score.get(i, 0.0),
                         graf_sti=stier.get(i)) for i in kilder]
        return list(self.rerank.rerank(sporring, pool, maks))[:maks]


def lag_retriever(sok, graf, rerank) -> Kandidatretriever:
    """Fabrikken i contracts/protocols.py FABRIKKER: SearchBackend, GraphStore og Reranker → Retriever."""
    return Kandidatretriever(sok, graf, rerank)


def lag_ekte_retriever(lover: list[str] | None = None) -> Kandidatretriever:
    """Den ekte retrieveren fra config: OpenSearch, Neo4j, Opper-rerank og Postgres for ledd.
    Embedding og reranking deler én Opper-klient, så `retriever.kostnad.sum_usd` er summen."""
    from retrieval.graf import Neo4jGraf
    from retrieval.opper import OpperHttp
    from retrieval.rerank import OpperReranker
    from retrieval.sok import OpenSearchSok

    opper = OpperHttp()
    r = Kandidatretriever(OpenSearchSok(opper=opper), Neo4jGraf(), OpperReranker(opper=opper), lover=lover)
    r.kostnad = opper.teller
    return r
