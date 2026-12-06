"""Normalisering av tekst før ordrett-sammenligning av sitat og lovledd."""
from __future__ import annotations

import re
import unicodedata

_ANFORSELSTEGN = re.compile(r"[\"'«»“”„‟‘’‚‛‹›`´]")
_STREKER = re.compile(r"[‐‑‒–—―−⁃]")
_MYK_BINDESTREK = "­"
_MELLOMROM = re.compile(r"\s+")
_FOR_TEGN = re.compile(r"\s+([,.;:!?)\]])")   # Lovdata-uttrekket har «§§ 10 og 11 ,»
_ETTER_PARENTES = re.compile(r"([(\[])\s+")
_KANTER = " .,;:!?…"


def normaliser(tekst: str) -> str:
    """Små bokstaver, ett mellomrom, uten anførselstegn, alle streker som «-».

    Mellomrom foran skilletegn og etter startparentes fjernes. Skilletegn og mellomrom
    i starten og slutten fjernes, så «… vederlaget.» matcher «… vederlaget entreprenøren».
    """
    t = unicodedata.normalize("NFKC", tekst).replace(_MYK_BINDESTREK, "")
    t = _ANFORSELSTEGN.sub("", t)
    t = _STREKER.sub("-", t)
    t = _MELLOMROM.sub(" ", t)
    t = _FOR_TEGN.sub(r"\1", t)
    t = _ETTER_PARENTES.sub(r"\1", t)
    return t.strip(_KANTER).casefold()


def ordrett(sitat: str, ledd_tekst: str) -> bool:
    """Sitatet finnes som delstreng i leddet etter normalisering. Tomt sitat er aldri ordrett."""
    s = normaliser(sitat)
    return bool(s) and s in normaliser(ledd_tekst)
