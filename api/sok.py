"""Søk i lovteksten for POST /sok, via hybridsøket i retrieval/ (BM25 + kNN mot OpenSearch).

`Sokemotor` er grensesnittet app.py bruker. `RetrievalSok` pakker inn en SearchBackend fra
retrieval/ (sync) og gjør treffene om til API-modellene.
"""
from __future__ import annotations

import asyncio
from typing import Any, Protocol

from .modeller import Kandidat, Ledd

K_STANDARD = 10
K_MAKS = 50


class Sokemotor(Protocol):
    async def sok(self, tekst: str, lover: list[str] | None, k: int) -> list[Kandidat]: ...


def _dict(obj: Any) -> dict:
    return obj.model_dump(mode="json") if hasattr(obj, "model_dump") else dict(obj)


class RetrievalSok:
    """Søk med en SearchBackend fra retrieval/. Standard er retrieval.OpenSearchSok fra config."""

    def __init__(self, backend: Any | None = None):
        if backend is None:
            from retrieval import OpenSearchSok
            backend = OpenSearchSok()
        self.backend = backend

    async def sok(self, tekst: str, lover: list[str] | None, k: int) -> list[Kandidat]:
        treff = await asyncio.to_thread(self.backend.sok, tekst, [], list(lover or []), k)
        ut = []
        for t in treff[:k]:
            d = _dict(t)
            ut.append(Kandidat(ledd=Ledd(**_dict(d["ledd"])), kilder=[getattr(x, "value", x) for x in d["kilder"]],
                               score=float(d["score"]), graf_sti=d.get("graf_sti")))
        return ut
