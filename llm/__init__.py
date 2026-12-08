"""llm/: Claude-kall og prompter (LLMClient i contracts/protocols.py). Se llm/README.md.

    from llm import lag_opper_klient
    klient = lag_opper_klient()
    fakta = klient.hent_fakta(klausul, "kj:Dagmulkt")
    klient.kostnad_usd, klient.kall      # kostnad og kall så langt
"""
from __future__ import annotations

from collections.abc import Callable

from config import innstillinger

from .cache import IngenCache, MinneCache, Svarcache, cachenokkel
from .falsk import FalskLLM
from .klient import Kall, LLMFeil, OpperLLM, UgyldigUtdata, lag_cache
from .prompter import PROMPTVERSJONER
from .skjema import IngenFaktaklasse, valider_sitater

ROLLER = ("fakta", "skriv", "eskaler")
MODELLER: dict[str, str] = {r: innstillinger()["modeller"][r] for r in ROLLER}


def lag_klient(send: Callable[[str, dict], dict]) -> OpperLLM:
    """LLMClient der send(sti, kropp) -> dict er én HTTP-forespørsel til Opper (contracts FABRIKKER)."""
    return OpperLLM(send, MODELLER, lag_cache(innstillinger()))


def lag_opper_klient(cache: Svarcache | None = None) -> OpperLLM:
    """Den ekte klienten. Med llm.leverandor = "codex" (config) går kallene via `codex exec` (llm/codex.py),
    ellers via Opper. Nøkkelen til Opper leses først ved første kall."""
    oppsett = innstillinger()
    cache = cache if cache is not None else lag_cache(oppsett)
    if oppsett.get("llm", {}).get("leverandor") == "codex":
        from .codex import MODELL, codex_send
        from .klient import INNSATS
        return OpperLLM(codex_send(INNSATS), {r: f"{MODELL}#{r}" for r in ROLLER}, cache)
    from .opper import opper_send
    return OpperLLM(opper_send(), MODELLER, cache)


KONTRAKT_IMPLEMENTASJONER = {"LLMClient": [FalskLLM, lag_opper_klient]}

__all__ = [
    "KONTRAKT_IMPLEMENTASJONER",
    "MODELLER",
    "PROMPTVERSJONER",
    "FalskLLM",
    "IngenCache",
    "IngenFaktaklasse",
    "Kall",
    "LLMFeil",
    "MinneCache",
    "OpperLLM",
    "Svarcache",
    "UgyldigUtdata",
    "cachenokkel",
    "lag_klient",
    "lag_opper_klient",
    "valider_sitater",
]
