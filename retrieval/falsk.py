"""Testfaker for SearchBackend, GraphStore, Reranker og Retriever. Uten nettverk.

Alle husker kallene i `self.kall` som (metode, argumenter).
"""
from __future__ import annotations

from schema.python.kontrakt import Begrep, Kandidat, Klausul


class FalskSok:
    """SearchBackend som gir `treff` (de første k), uansett tekst."""

    def __init__(self, treff: list[Kandidat] | None = None) -> None:
        self.treff = list(treff or [])
        self.kall: list[tuple[str, tuple]] = []

    def sok(self, tekst: str, begreper: list[str], lover: list[str], k: int) -> list[Kandidat]:
        self.kall.append(("sok", (tekst, list(begreper), list(lover), k)))
        return self.treff[:k]


class FalskGraf:
    """GraphStore med faste svar: `begrep_ledd` {begrep: [ledd_id]}, `naboer` {ledd_id: [ledd_id]}
    og `begreper` (Begrep-er med pakrevd_i)."""

    def __init__(self, begrep_ledd: dict[str, list[str]] | None = None, naboer: dict[str, list[str]] | None = None,
                 begreper: list[Begrep] | None = None) -> None:
        self.begrep_ledd = dict(begrep_ledd or {})
        self.naboer = dict(naboer or {})
        self.begreper = list(begreper or [])
        self.kall: list[tuple[str, tuple]] = []

    def ledd_for_begrep(self, begreper: list[str], lover: list[str]) -> list[str]:
        self.kall.append(("ledd_for_begrep", (list(begreper), list(lover))))
        return list(dict.fromkeys(i for b in begreper for i in self.begrep_ledd.get(b, [])))

    def utvid(self, ledd: list[str], kanter: list[str], dybde: int = 1) -> list[tuple[str, list[str]]]:
        self.kall.append(("utvid", (list(ledd), list(kanter), dybde)))
        ut: dict[str, list[str]] = {}
        for fra in ledd:
            for til in self.naboer.get(fra, []):
                if til not in ledd:
                    ut.setdefault(til, [fra, til])
        return list(ut.items())

    def pakrevde_begreper(self, type: str) -> list[Begrep]:
        self.kall.append(("pakrevde_begreper", (type,)))
        return [b for b in self.begreper if type in [getattr(t, "value", t) for t in (b.pakrevd_i or [])]]


class FalskReranker:
    """Reranker som beholder rekkefølgen og kutter ved `topp`."""

    def __init__(self) -> None:
        self.kall: list[tuple[str, tuple]] = []

    def rerank(self, sporring: str, kandidater: list[Kandidat], topp: int = 30) -> list[Kandidat]:
        self.kall.append(("rerank", (sporring, len(kandidater), topp)))
        return list(kandidater)[:topp]


class FalskRetriever:
    """Retriever som gir `kandidater` (de første maks)."""

    def __init__(self, kandidater: list[Kandidat] | None = None) -> None:
        self.kandidater = list(kandidater or [])
        self.kall: list[tuple[str, tuple]] = []

    def finn_kandidater(self, klausul: Klausul, begreper: list[str], maks: int = 30) -> list[Kandidat]:
        self.kall.append(("finn_kandidater", (klausul, list(begreper), maks)))
        return self.kandidater[:maks]
