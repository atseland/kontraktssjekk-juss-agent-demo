"""Svarcache og kostnadsteller for kall mot Opper.

Cachen er nøklet på (modell, sha256 av forespørselen), som docs/kontrakter.md §10 sier.
`MinneCache` er standard. En Postgres-tabell kan kobles til senere ved å implementere
`SvarCache` (hent/lagre) og gi den til klienten.
"""
from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


def foresporsel_hash(kropp: dict) -> str:
    """sha256 av forespørselen i kanonisk JSON (sorterte nøkler)."""
    return hashlib.sha256(json.dumps(kropp, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


@runtime_checkable
class SvarCache(Protocol):
    def hent(self, modell: str, nokkel: str) -> dict | None: ...
    def lagre(self, modell: str, nokkel: str, svar: dict) -> None: ...


class MinneCache:
    """Cache i minnet for prosessen. Tråsikker."""

    def __init__(self) -> None:
        self._data: dict[tuple[str, str], dict] = {}
        self._las = threading.Lock()

    def hent(self, modell: str, nokkel: str) -> dict | None:
        with self._las:
            svar = self._data.get((modell, nokkel))
        return json.loads(json.dumps(svar)) if svar is not None else None

    def lagre(self, modell: str, nokkel: str, svar: dict) -> None:
        with self._las:
            self._data[(modell, nokkel)] = json.loads(json.dumps(svar))


class IngenCache:
    """Brukes når budsjett.cache er av."""

    def hent(self, modell: str, nokkel: str) -> dict | None:
        return None

    def lagre(self, modell: str, nokkel: str, svar: dict) -> None:
        pass


@dataclass(frozen=True)
class Kall:
    """Ett kall mot Opper (eller ett cachetreff, med kostnad 0)."""
    type: str
    modell: str
    kostnad_usd: float
    generasjon_id: str | None
    latens_ms: int
    fra_cache: bool


class Kostnadsteller:
    """Samler kostnad og generasjons-ID-er fra svarheaderne (x-opper-cost, x-generation-id).

    Kalleren leser `sum_usd` (og `kall`) etter en kjøring og nullstiller ved behov.
    """

    def __init__(self) -> None:
        self._kall: list[Kall] = []
        self._las = threading.Lock()

    def registrer(self, kall: Kall) -> None:
        with self._las:
            self._kall.append(kall)

    @property
    def kall(self) -> list[Kall]:
        with self._las:
            return list(self._kall)

    @property
    def sum_usd(self) -> float:
        with self._las:
            return sum(k.kostnad_usd for k in self._kall)

    @property
    def generasjons_ider(self) -> list[str]:
        with self._las:
            return [k.generasjon_id for k in self._kall if k.generasjon_id]

    def nullstill(self) -> None:
        with self._las:
            self._kall.clear()
