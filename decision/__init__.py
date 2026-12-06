"""decision/: beslutninger via Opper Decisions API (Jev). Se decision/README.md."""
from decision.begreper import Begrepsinfo, last_begreper
from decision.cache import IngenCache, Kall, Kostnadsteller, MinneCache, SvarCache
from decision.falsk import FalskBeslutningsklient, FalskMapping
from decision.kildetekst import Kildetekst
from decision.klient import JevKlient, les_terskler
from decision.mapping import MAPPING, JevMapping

KONTRAKT_IMPLEMENTASJONER = {
    "DecisionClient": [JevKlient, FalskBeslutningsklient],
    "DecisionMapping": [JevMapping, FalskMapping],
}

__all__ = [
    "KONTRAKT_IMPLEMENTASJONER",
    "MAPPING",
    "Begrepsinfo",
    "FalskBeslutningsklient",
    "FalskMapping",
    "IngenCache",
    "JevKlient",
    "JevMapping",
    "Kall",
    "Kildetekst",
    "Kostnadsteller",
    "MinneCache",
    "SvarCache",
    "last_begreper",
    "les_terskler",
]
