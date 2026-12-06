"""Cache for svar fra modellen, på (modell, hash av forespørselen).

Docs §10: svar caches i en egen cachetabell. Minnecachen her er standard; en Postgres-tabell
kan kobles på senere ved å implementere Svarcache og gi den til OpperLLM. Bare svar som besto
valideringen, lagres.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Protocol, runtime_checkable


def cachenokkel(modell: str, kropp: dict) -> str:
    """sha256 av modell og forespørselen (sorterte nøkler), så samme spørsmål gir samme nøkkel."""
    tekst = json.dumps(kropp, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(f"{modell}\n{tekst}".encode()).hexdigest()


@runtime_checkable
class Svarcache(Protocol):
    def hent(self, nokkel: str) -> dict | None: ...
    def lagre(self, nokkel: str, modell: str, svar: dict) -> None: ...


class MinneCache:
    """Lever så lenge prosessen. Gir kopier, så kalleren ikke endrer det som ligger lagret."""

    def __init__(self) -> None:
        self._data: dict[str, dict] = {}

    def hent(self, nokkel: str) -> dict | None:
        svar = self._data.get(nokkel)
        return copy.deepcopy(svar) if svar is not None else None

    def lagre(self, nokkel: str, modell: str, svar: dict) -> None:
        self._data[nokkel] = copy.deepcopy(svar)

    def __len__(self) -> int:
        return len(self._data)


class IngenCache:
    """Når budsjett.cache er slått av."""

    def hent(self, nokkel: str) -> dict | None:
        return None

    def lagre(self, nokkel: str, modell: str, svar: dict) -> None:
        pass
