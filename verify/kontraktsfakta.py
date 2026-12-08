"""Kildekontroll av Kontraktsfakta (docs/kontraktsendringer/004, «Kildekontroll»).

Et felt brukes bare når et Feltsitat for feltet finnes ordrett i kontrakten. For vederlag_kr må sitatet
i tillegg binde beløpet til totalen: nøyaktig ett kronebeløp, lik verdien, en totalfrase og ingen
ord som peker på noe annet (ekskl. mva., garanti, G …). Felt som ikke består, blir null (ukjent).
omfang som ikke består, blir «uavklart».
"""
from __future__ import annotations

import re

from schema.python.kontrakt import Kontraktsfakta, Omfang

from .normalisering import normaliser, ordrett

_BELOP = re.compile(r"(\d{1,3}(?:[  .]\d{3})+|\d+)(?:,\d+)?\s*(?:kr|kroner|NOK)\b", re.IGNORECASE)
_TOTALFRASER = ("samlet vederlag", "samla vederlag", "avtalt vederlag", "fastpris", "kontraktssum", "totalpris")
_UTELUKKER = re.compile(r"ekskl|eksklusiv|garanti|grunnbeløp|\bG\b|forskudd|dagmulkt", re.IGNORECASE)


def belop_i(tekst: str) -> list[float]:
    """Kronebeløpene i teksten, f.eks. «6 500 000 kr» → 6500000.0."""
    return [float(re.sub(r"[  .]", "", m.group(1))) for m in _BELOP.finditer(normaliser(tekst))]


def _vederlag_stottes(sitat: str, verdi: float) -> bool:
    belop = belop_i(sitat)
    if len(belop) != 1 or abs(belop[0] - verdi) > 0.5:
        return False
    liten = normaliser(sitat).lower()
    return any(f in liten for f in _TOTALFRASER) and not _UTELUKKER.search(sitat)


def kontroller_kontraktsfakta(fakta: Kontraktsfakta, kontrakt) -> Kontraktsfakta:
    """Kontraktsfakta med bare de feltene som er støttet av kontrakten. Endrer ikke argumentet."""
    klausuler = kontrakt.get("klausuler") if isinstance(kontrakt, dict) else getattr(kontrakt, "klausuler", None)
    kilde = "\n".join((k.get("tekst") if isinstance(k, dict) else k.tekst) or "" for k in klausuler or [])
    sitater = [s for s in fakta.sitater or [] if ordrett(s.tekst, kilde)]

    def stottet(felt: str, ekstra=lambda tekst: True) -> bool:
        return any(s.felt == felt and ekstra(s.tekst) for s in sitater)

    ut = fakta.model_copy(deep=True)
    ut.sitater = sitater
    if ut.vederlag_kr is not None and not stottet("vederlag_kr", lambda t: _vederlag_stottes(t, ut.vederlag_kr)):
        ut.vederlag_kr = None
    if ut.omfatter_rett_til_grunn is not None and not stottet("omfatter_rett_til_grunn"):
        ut.omfatter_rett_til_grunn = None
    if ut.omfang != Omfang.innenfor and not stottet("omfang"):
        ut.omfang = Omfang.uavklart
    return ut
