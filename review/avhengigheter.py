"""Domenemodulene aktivitetene bruker. Settes én gang per prosess (worker, kjor eller test).

Klientene som koster penger (DecisionClient, LLMClient) lages på nytt for hvert aktivitetskall med en
felles cache. Da kan kostnaden leses eksakt per kall, også når klausuler kjører parallelt.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from review.lager import Lager


def les_kostnad(klient: Any) -> float:
    """Kostnad i USD for en klient: llm har kostnad_usd, decision har teller.sum_usd. Fakes gir 0."""
    k = getattr(klient, "kostnad_usd", None)
    if k is None and (teller := getattr(klient, "teller", None)) is not None:
        k = getattr(teller, "sum_usd", None)
    return float(k or 0.0)


@dataclass
class Avhengigheter:
    parser: Any                                   # DocumentParser
    retriever: Any                                # Retriever
    beslutning: Callable[[], Any]                 # ny DecisionClient per kall
    llm: Callable[[], Any]                        # ny LLMClient per kall
    verifier: Callable[[Any, Callable], Any]      # (DecisionClient, ledd) -> Verifier
    skriver: Any                                  # OutputWriter
    lager: Lager
    begreper: Callable[[], list]                  # begreper med pakrevd_i (decision.last_begreper)
    playbook: Callable[[], list]                  # Playbookregel[]
    budsjett_usd: float
    kostnad: Callable[[Any], float] = les_kostnad


_AVH: Avhengigheter | None = None


def sett_avhengigheter(avh: Avhengigheter) -> None:
    global _AVH
    _AVH = avh


def hent_avhengigheter() -> Avhengigheter:
    if _AVH is None:
        raise RuntimeError("review: avhengighetene er ikke satt (sett_avhengigheter i worker eller test)")
    return _AVH
