"""Rå kildetekst til Jev.

Jev skal bare få rå tekst: klausuler fra kontrakten og lovledd. En `Kildetekst` kan derfor
bare lages fra et objekt med `.id` og `.tekst` (en Klausul eller et Ledd), aldri fra en fri
streng. Slik kommer det ingen LLM-oppsummeringer inn i `input`.
"""
from __future__ import annotations

from typing import Any


class Kildetekst:
    """Én eller flere biter rå kildetekst, hver merket med sin ID.

    Lages med `Kildetekst.fra_klausul(klausul)` eller `Kildetekst.fra_ledd(ledd)`.
    Biter slås sammen med `+`. `Kildetekst("…")` gir TypeError.
    """

    __slots__ = ("_deler",)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError("Kildetekst kan bare lages med Kildetekst.fra_klausul() eller Kildetekst.fra_ledd()")

    @classmethod
    def _lag(cls, deler: tuple[tuple[str, str], ...]) -> Kildetekst:
        obj = object.__new__(cls)
        object.__setattr__(obj, "_deler", deler)
        return obj

    @staticmethod
    def _les(kilde: Any) -> tuple[str, str]:
        if isinstance(kilde, (str, bytes)):
            raise TypeError("Kildetekst lages av en Klausul eller et Ledd, ikke av en streng")
        kid, tekst = getattr(kilde, "id", None), getattr(kilde, "tekst", None)
        if not isinstance(kid, str) or not kid or not isinstance(tekst, str) or not tekst.strip():
            raise TypeError("Kilden må ha .id og .tekst som ikke-tomme strenger")
        return kid, tekst

    @classmethod
    def fra_klausul(cls, klausul: Any) -> Kildetekst:
        """Klausulen merkes med nummeret, dvs. delen av KlausulId etter siste «/» («[7.3] …»)."""
        kid, tekst = cls._les(klausul)
        return cls._lag(((kid.rsplit("/", 1)[-1], tekst),))

    @classmethod
    def fra_ledd(cls, ledd: Any) -> Kildetekst:
        """Leddet merkes med hele LeddId («[LOV-1997-06-13-43/§18/2] …»)."""
        return cls._lag((cls._les(ledd),))

    def __setattr__(self, navn: str, verdi: Any) -> None:
        raise AttributeError("Kildetekst kan ikke endres")

    def __add__(self, annen: object) -> Kildetekst:
        if not isinstance(annen, Kildetekst):
            return NotImplemented
        return Kildetekst._lag(self._deler + annen._deler)

    @property
    def merker(self) -> list[str]:
        """ID-ene tekstbitene er merket med, i rekkefølge."""
        return [m for m, _ in self._deler]

    def tekst(self) -> str:
        """Teksten slik Jev får den: én blokk per kilde, «[ID] tekst»."""
        return "\n\n".join(f"[{m}] {t}" for m, t in self._deler)

    def __repr__(self) -> str:
        return f"Kildetekst({', '.join(self.merker)})"


def samle(deler: Kildetekst | list[Kildetekst] | tuple[Kildetekst, ...]) -> Kildetekst:
    """Én Kildetekst fra én eller flere. Alt som ikke er Kildetekst, gir TypeError."""
    if isinstance(deler, Kildetekst):
        return deler
    if not isinstance(deler, (list, tuple)) or not deler:
        raise TypeError("Forventet Kildetekst eller en ikke-tom liste av Kildetekst")
    ut = None
    for d in deler:
        if not isinstance(d, Kildetekst):
            raise TypeError(f"Forventet Kildetekst, fikk {type(d).__name__}")
        ut = d if ut is None else ut + d
    return ut
