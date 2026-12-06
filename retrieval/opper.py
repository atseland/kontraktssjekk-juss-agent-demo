"""Felles HTTP-klient mot Opper for embeddings og reranking, med kostnadsteller.

Nøkkelen hentes med config.opper_nokkel() først ved første kall, og skrives aldri ut.
Kostnaden leses fra `x-opper-cost`, ellers `x-generation-cost` (rerank sender bare den siste).
"""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from config import innstillinger, opper_nokkel


@dataclass
class Kostnadsteller:
    """Summen av kostnaden (USD) for kallene mot Opper, per endepunkt."""

    sum_usd: float = 0.0
    kall: list[tuple[str, float]] = field(default_factory=list)
    _las: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def registrer(self, sti: str, usd: float) -> None:
        with self._las:
            self.sum_usd += usd
            self.kall.append((sti, usd))


class OpperHttp:
    """Én httpx-klient mot Opper. Lat: kobler seg ikke opp før første `post`."""

    def __init__(self, *, base_url: str | None = None, nokkel: Callable[[], str] = opper_nokkel,
                 transport: httpx.BaseTransport | None = None, teller: Kostnadsteller | None = None,
                 tidsavbrudd_s: float = 15.0) -> None:
        self._base_url = base_url or innstillinger()["opper"]["base_url"]
        self._nokkel = nokkel
        self._transport = transport
        self._tidsavbrudd = tidsavbrudd_s
        self._http: httpx.Client | None = None
        self.teller = teller or Kostnadsteller()

    def post(self, sti: str, kropp: dict) -> dict:
        if self._http is None:
            self._http = httpx.Client(base_url=self._base_url, transport=self._transport, timeout=self._tidsavbrudd,
                                      headers={"Authorization": f"Bearer {self._nokkel()}"})
        for forsok in range(3):
            r = self._http.post(sti, json=kropp)
            if r.status_code < 500 and r.status_code != 429:
                break
            time.sleep(0.5 * 2 ** forsok)
        if r.status_code != 200:
            raise RuntimeError(f"Opper {sti} svarte {r.status_code}: {r.text[:300]}")
        kostnad = r.headers.get("x-opper-cost") or r.headers.get("x-generation-cost")
        self.teller.registrer(sti, float(kostnad) if kostnad else 0.0)
        return r.json()
