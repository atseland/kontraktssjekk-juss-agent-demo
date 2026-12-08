"""Grensesnittene mellom review/ og domenemodulene. LÅST kontrakt.

Typene (Klausul, Ledd, Beslutning …) er klassene i schema.linkml.yaml, generert til
schema/python. Her står de som strenger, så kontrakten ikke avhenger av generert kode.

Porttestene (G5–G8) sjekker for hver implementasjon:
  - at den består isinstance(obj, <Protocol>)
  - at metodene har samme parameternavn i samme rekkefølge som her
Implementasjonene meldes inn i <modul>/__init__.py som
    KONTRAKT_IMPLEMENTASJONER = {"<Protocol>": [fabrikk, …]}
der minst én fabrikk lager en testfake med klassenavn som starter på "Falsk".
"""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

# Hvilken modul som eier hvert grensesnitt.
EIERE = {
    "DocumentParser": "parse",
    "SearchBackend": "retrieval",
    "GraphStore": "retrieval",
    "Reranker": "retrieval",
    "Retriever": "retrieval",
    "DecisionClient": "decision",
    "DecisionMapping": "decision",
    "LLMClient": "llm",
    "Verifier": "verify",
    "OutputWriter": "output",
}


# Fabrikkfunksjoner som setter sammen de ekte implementasjonene av deler som kan byttes
# ut med testdobler. Porttestene (G7, G8, G11) kaller dem med testdobler og sjekker
# oppførselen, ikke bare signaturen. Verdien er parameternavnene i rekkefølge.
FABRIKKER = {
    # sok/graf/rerank: SearchBackend/GraphStore/Reranker. Gir en Retriever.
    "retrieval.lag_retriever": ["sok", "graf", "rerank"],
    # send(sti: str, kropp: dict) -> dict: én HTTP-forespørsel til Opper. Gir en LLMClient.
    "llm.lag_klient": ["send"],
    # beslutning: DecisionClient. ledd(ledd_id: str) -> Ledd. Gir en Verifier.
    "verify.lag_verifier": ["beslutning", "ledd"],
}


@runtime_checkable
class DocumentParser(Protocol):
    def parse(self, fil: bytes, filnavn: str) -> "Kontrakt": ...


@runtime_checkable
class SearchBackend(Protocol):
    def sok(self, tekst: str, begreper: list[str], lover: list[str], k: int) -> list["Kandidat"]: ...


@runtime_checkable
class GraphStore(Protocol):
    def ledd_for_begrep(self, begreper: list[str], lover: list[str]) -> list[str]: ...
    def utvid(self, ledd: list[str], kanter: list[str], dybde: int = 1) -> list[tuple[str, list[str]]]: ...
    def pakrevde_begreper(self, type: str) -> list["Begrep"]: ...


@runtime_checkable
class Reranker(Protocol):
    def rerank(self, sporring: str, kandidater: list["Kandidat"], topp: int = 30) -> list["Kandidat"]: ...


@runtime_checkable
class Retriever(Protocol):
    def finn_kandidater(self, klausul: "Klausul", begreper: list[str], maks: int = 30) -> list["Kandidat"]: ...


@runtime_checkable
class DecisionClient(Protocol):
    def klassifiser(self, klausul: "Klausul") -> "Beslutning": ...
    def velg_ledd(self, klausul: "Klausul", kandidater: list["Kandidat"]) -> "Beslutning": ...
    def vurder(self, klausul: "Klausul", ledd: list["Ledd"], regler: list["Playbookregel"]) -> "Beslutning": ...
    def stotter(self, ledd: "Ledd", pastand: str) -> "Beslutning": ...
    def regulerer(self, kontrakt: "Kontrakt", begrep: "Begrep") -> "Beslutning": ...


@runtime_checkable
class DecisionMapping(Protocol):
    """Ren, nettverksfri oversettelse mellom domenet og Opper Decisions (decide.schema.json).

    til_foresporsel tar bare imot decision.Kildetekst (ikke str) og gir en forespørsel
    som validerer mot decide.schema.json#/$defs/foresporsel.
    fra_svar gir en Beslutning (som dict) etter reglene i x-testtilfeller.
    """
    def til_foresporsel(self, type: str, kildetekst: Any, sporsmal: list[dict], modell: str) -> dict: ...
    def fra_svar(self, type: str, svar: dict, terskel: float, modell: str) -> dict: ...


@runtime_checkable
class LLMClient(Protocol):
    def hent_fakta(self, klausul: "Klausul", begrep: str) -> "Fakta": ...
    def hent_kontraktsfakta(self, kontrakt: "Kontrakt") -> "Kontraktsfakta": ...
    def skriv_funn(self, klausul: "Klausul", ledd: list["Ledd"], vurdering: str,
                   regelbrudd: list["Regelbrudd"]) -> "FunnUtkast": ...
    def eskaler(self, klausuler: list["Klausul"], ledd: list["Ledd"], sporsmal: str) -> "Eskalering": ...


@runtime_checkable
class Verifier(Protocol):
    def sjekk_regler(self, fakta: "Fakta", begrep: str) -> list["Regelbrudd"]: ...
    def sjekk_omfang(self, fakta: "Kontraktsfakta") -> list["Regelbrudd"]: ...
    def verifiser(self, sitat: "Sitat", pastand: str) -> "Verifisering": ...


@runtime_checkable
class OutputWriter(Protocol):
    def skriv(self, kontrakt: "Kontrakt", kildefil: bytes, funn: list["Funn"]) -> bytes: ...
