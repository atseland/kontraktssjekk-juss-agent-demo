"""Ren, nettverksfri oversettelse mellom domenet og Opper Decisions.

Fasit: contracts/decide.schema.json (`$defs/foresporsel`, `x-regler`, `x-testtilfeller`).
"""
from __future__ import annotations

from typing import Any

from decision.kildetekst import samle

BESLUTNINGSTYPER = ("KLASSIFISER_BEGREP", "VELG_LEDD", "VURDER_SAMSVAR", "STOTTER_PASTAND", "REGULERER_BEGREP")
# Ett predicate per alternativ (name = alternativets ID). Gir liste i `valgt`.
FLERE_PREDICATE = frozenset({"KLASSIFISER_BEGREP", "VELG_LEDD"})
# Alternativet som betyr «avstår» i et choice-spørsmål.
AVSTA_ALTERNATIV = {"VURDER_SAMSVAR": "KAN_IKKE_AVGJORES"}
MAKS_SPORSMAL = 32


def _sjekk_type(type: str) -> None:
    if type not in BESLUTNINGSTYPER:
        raise ValueError(f"Ukjent Beslutningstype: {type!r}")


def _utfall(avsta: bool, konfidens: float, terskel: float) -> str:
    """x-regler.utfall: avstå-regelen først; ellers konfidens ≥ terskel gir godta, ellers eskaler."""
    if avsta:
        return "avsta"
    return "godta" if konfidens >= terskel else "eskaler"


class JevMapping:
    """DecisionMapping (contracts/protocols.py)."""

    def til_foresporsel(self, type: str, kildetekst: Any, sporsmal: list[dict], modell: str) -> dict:
        """Forespørsel etter decide.schema.json#/$defs/foresporsel.

        `kildetekst` er en Kildetekst eller en liste av dem. En str gir TypeError.
        """
        _sjekk_type(type)
        kt = samle(kildetekst)
        if not sporsmal:
            raise ValueError("Minst ett spørsmål trengs")
        if len(sporsmal) > MAKS_SPORSMAL:
            raise ValueError(f"Høyst {MAKS_SPORSMAL} spørsmål per kall, fikk {len(sporsmal)}")
        if not modell:
            raise ValueError("Modell mangler")
        return {"model": modell, "input": kt.tekst(), "questions": [dict(s) for s in sporsmal]}

    def fra_svar(self, type: str, svar: dict, terskel: float, modell: str) -> dict:
        """Beslutning (som dict) etter x-regler. latens_ms legges på av klienten."""
        _sjekk_type(type)
        svarene = svar.get("answers") if isinstance(svar, dict) else None
        if not isinstance(svarene, list) or not svarene:
            raise ValueError("Svaret fra Opper mangler answers")
        felles = {"type": type, "terskel": terskel, "modell": modell}
        if type in FLERE_PREDICATE:
            return {**felles, **self._flere_predicate(svarene, terskel)}
        return {**felles, **self._ett_svar(type, svarene[0], terskel)}

    @staticmethod
    def _flere_predicate(svarene: list[dict], terskel: float) -> dict:
        valgt, sannsynligheter, konfidenser, refusal = [], [], [], False
        for a in svarene:
            if a.get("type") == "refusal":
                refusal = True
                konfidenser.append(0.0)
                continue
            if a.get("type") != "predicate":
                raise ValueError(f"Forventet predicate eller refusal, fikk {a.get('type')!r}")
            p, navn = float(a["probability"]), a.get("name")
            if not navn:
                raise ValueError("Predicate-svar uten name kan ikke knyttes til et alternativ")
            sannsynligheter.append({"alternativ": navn, "sannsynlighet": p})
            konfidenser.append(max(p, 1 - p))
            if p >= 0.5:
                valgt.append(navn)
        konfidens = min(konfidenser)
        avsta = not valgt and not refusal
        return {"valgt": valgt, "sannsynligheter": sannsynligheter, "konfidens": konfidens,
                "utfall": _utfall(avsta, konfidens, terskel)}

    @staticmethod
    def _ett_svar(type: str, a: dict, terskel: float) -> dict:
        art = a.get("type")
        if art == "refusal":
            return {"valgt": None, "konfidens": 0.0, "utfall": "avsta"}
        if art == "predicate":
            p = float(a["probability"])
            konfidens = max(p, 1 - p)
            return {"valgt": p >= 0.5,
                    "sannsynligheter": [{"alternativ": a.get("name") or "ja", "sannsynlighet": p}],
                    "konfidens": konfidens, "utfall": _utfall(False, konfidens, terskel)}
        if art == "choice":
            valgt, konfidens = a["choice"], float(a["confidence"])
            sannsynligheter = [{"alternativ": str(s["value"]), "sannsynlighet": float(s["probability"])}
                               for s in a.get("probabilities") or []]
            avsta = AVSTA_ALTERNATIV.get(type) is not None and valgt == AVSTA_ALTERNATIV[type]
            return {"valgt": valgt, "sannsynligheter": sannsynligheter, "konfidens": konfidens,
                    "utfall": _utfall(avsta, konfidens, terskel)}
        raise ValueError(f"Ukjent svartype fra Opper: {art!r}")


MAPPING = JevMapping()
