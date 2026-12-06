"""Testfakes for DecisionClient og DecisionMapping. Uten nettverk."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from decision.mapping import JevMapping
from schema.python.kontrakt import Beslutning

_TYPER = {"klassifiser": "KLASSIFISER_BEGREP", "velg_ledd": "VELG_LEDD", "vurder": "VURDER_SAMSVAR",
          "stotter": "STOTTER_PASTAND", "regulerer": "REGULERER_BEGREP"}


class FalskBeslutningsklient:
    """DecisionClient som gir faste svar og husker kallene (`self.kall`).

    `svar` er en ordbok fra metodenavn til en Beslutning eller en funksjon som får
    argumentene og gir en Beslutning. Standard er «avsta» med konfidens 0.
    """

    def __init__(self, svar: dict[str, Beslutning | Callable[..., Beslutning]] | None = None) -> None:
        self.svar = dict(svar or {})
        self.kall: list[tuple[str, tuple]] = []

    def _svar(self, metode: str, *args: Any) -> Beslutning:
        self.kall.append((metode, args))
        s = self.svar.get(metode)
        if callable(s):
            return s(*args)
        if s is not None:
            return s
        valgt = [] if metode in ("klassifiser", "velg_ledd") else None
        return Beslutning(type=_TYPER[metode], valgt=valgt, konfidens=0.0, utfall="avsta", terskel=0.0,
                          modell="falsk", latens_ms=0)

    def klassifiser(self, klausul):
        return self._svar("klassifiser", klausul)

    def velg_ledd(self, klausul, kandidater):
        return self._svar("velg_ledd", klausul, kandidater)

    def vurder(self, klausul, ledd, regler):
        return self._svar("vurder", klausul, ledd, regler)

    def stotter(self, ledd, pastand):
        return self._svar("stotter", ledd, pastand)

    def regulerer(self, kontrakt, begrep):
        return self._svar("regulerer", kontrakt, begrep)


class FalskMapping(JevMapping):
    """Samme mapping som MAPPING, men husker kallene (`self.kall`)."""

    def __init__(self) -> None:
        self.kall: list[tuple[str, str]] = []

    def til_foresporsel(self, type, kildetekst, sporsmal, modell):
        self.kall.append(("til_foresporsel", type))
        return super().til_foresporsel(type, kildetekst, sporsmal, modell)

    def fra_svar(self, type, svar, terskel, modell):
        self.kall.append(("fra_svar", type))
        return super().fra_svar(type, svar, terskel, modell)
