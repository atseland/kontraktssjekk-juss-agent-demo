"""Den ekte send-funksjonen: én HTTP-forespørsel til Opper.

Valg: et tynt httpx-lag i stedet for Anthropic-SDK-en med base_url (docs §10). anthropic er ikke en
avhengighet i repoet, kontrakten krever sømmen send(sti, kropp) -> dict, og vi trenger svarheaderen
x-opper-cost, som legges inn i svaret under KOSTNAD_FELT. Nøkkelen leses først ved første kall.
"""
from __future__ import annotations

from collections.abc import Callable

import httpx

from config import innstillinger, opper_nokkel

from .klient import KOSTNAD_FELT, LLMFeil


class OpperFeil(LLMFeil):
    def __init__(self, status: int, tekst: str) -> None:
        super().__init__(f"Opper svarte {status}: {tekst[:500]}")
        self.status = status


def opper_send(base_url: str | None = None, timeout: float = 300.0) -> Callable[[str, dict], dict]:
    klient: httpx.Client | None = None

    def send(sti: str, kropp: dict) -> dict:
        nonlocal klient
        if klient is None:
            klient = httpx.Client(base_url=base_url or innstillinger()["opper"]["base_url"], timeout=timeout)
        nokkel = opper_nokkel()
        r = klient.post(sti, json=kropp, headers={
            "Authorization": f"Bearer {nokkel}",
            "x-api-key": nokkel,
            "anthropic-version": "2023-06-01",
        })
        if r.status_code >= 400:
            raise OpperFeil(r.status_code, r.text)
        svar = r.json()
        if (kostnad := r.headers.get("x-opper-cost")) is not None:
            svar[KOSTNAD_FELT] = float(kostnad)
        return svar

    return send
