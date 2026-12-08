"""Testfake for LLMClient: deterministiske svar uten nettverk."""
from __future__ import annotations

from typing import Any

from schema.python.kontrakt import Eskalering, FunnUtkast, Kontraktsfakta, Omfang, Pastand, Sitat, Vurdering

from .skjema import faktaklasse


def _verdi(obj: Any, navn: str) -> Any:
    return obj.get(navn) if isinstance(obj, dict) else getattr(obj, navn, None)


class FalskLLM:
    """Faktaene er tomme bortsett fra sitatet (klausulens første setning). Funn og eskalering siterer
    starten av første ledd ordrett, så verify/ kan teste mot dem."""

    def __init__(self) -> None:
        self.kall: list[tuple[str, tuple]] = []

    def hent_fakta(self, klausul, begrep):
        self.kall.append(("hent_fakta", (klausul, begrep)))
        tekst = _verdi(klausul, "tekst")
        return faktaklasse(begrep)(klausul_id=_verdi(klausul, "id"), begrep=begrep,
                                   sitat=tekst.split(". ")[0])

    def hent_kontraktsfakta(self, kontrakt):
        self.kall.append(("hent_kontraktsfakta", (kontrakt,)))
        return Kontraktsfakta(kontrakt_id=_verdi(kontrakt, "id"), omfang=Omfang.innenfor, sitater=[])

    def _sitater(self, ledd) -> list[Sitat]:
        return [Sitat(ledd_id=_verdi(ledd[0], "id"), tekst=_verdi(ledd[0], "tekst")[:60])] if ledd else []

    def skriv_funn(self, klausul, ledd, vurdering, regelbrudd):
        self.kall.append(("skriv_funn", (klausul, ledd, vurdering, regelbrudd)))
        return FunnUtkast(
            begrunnelse=f"Falsk begrunnelse for klausul {_verdi(klausul, 'nummer')} ({getattr(vurdering, 'value', vurdering)}).",
            forslag_tekst=None, alvorlighet="middels",
            pastander=[Pastand(tekst="Falsk påstand.", sitat=s) for s in self._sitater(ledd)])

    def eskaler(self, klausuler, ledd, sporsmal):
        self.kall.append(("eskaler", (klausuler, ledd, sporsmal)))
        return Eskalering(vurdering=Vurdering.KAN_IKKE_AVGJORES, begrunnelse="Falsk eskalering.",
                          sitater=self._sitater(ledd), usikker=True)
