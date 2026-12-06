"""Røyktest mot ekte Opper. Koster penger (ca. $0.05), så den kjører ikke i pytest.

    uv run python -m llm.royktest [--lov kilder/lov/buofl.txt] [--uten-eskaler]

Henter fakta fra tre klausuler i samples/contracts/, skriver ett funn og gjør én eskalering,
og sjekker at sitatene er ordrette utdrag av leddene modellen fikk.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path

from schema.python.kontrakt import Anker, Klausul, Ledd

from . import lag_opper_klient
from .skjema import er_ordrett

ROT = Path(__file__).resolve().parents[1]
LOV_ID = "LOV-1997-06-13-43"
KONTRAKT_ID = "01JF3K7Q2M8V4X6Z9B1C3D5E7G"


def klausul(fil: str, nummer: str) -> Klausul:
    tekst = (ROT / "samples" / "contracts" / fil).read_text(encoding="utf-8")
    m = re.search(rf"^\*\*{re.escape(nummer)}(?: ([^*]*?))?\.?\*\* (.+)$", tekst, re.MULTILINE)
    assert m, f"fant ikke punkt {nummer} i {fil}"
    return Klausul(id=f"{KONTRAKT_ID}/{nummer}", nummer=nummer, overskrift=m.group(1) or None,
                   tekst=m.group(2).strip(), anker=Anker(fra_avsnitt=0, til_avsnitt=0))


def ledd(lovfil: Path, paragraf: str, nr: int) -> Ledd:
    for linje in lovfil.read_text(encoding="utf-8").splitlines():
        if linje.startswith(f"§ {paragraf} ({nr}) "):
            return Ledd(id=f"{LOV_ID}/§{paragraf}/{nr}", lov_id=LOV_ID, lov_kort="buofl", paragraf=paragraf,
                        ledd_nr=nr, tekst=linje.split(") ", 1)[1], url=f"https://lovdata.no/lov/1997-06-13-43/§{paragraf}")
    raise LookupError(f"§ {paragraf} ({nr}) mangler i {lovfil}")


def vis(tittel: str, obj) -> None:
    print(f"\n=== {tittel}\n{json.dumps(obj.model_dump(exclude_none=True), ensure_ascii=False, indent=2)}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--lov", type=Path, default=ROT / "kilder" / "lov" / "buofl.txt")
    p.add_argument("--uten-eskaler", action="store_true")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    k = lag_opper_klient()
    dagmulkt = klausul("U4-mindre-arbeid-under-2G.md", "7.3")
    garanti = klausul("U1-ferdighus-egen-tomt.md", "7.1.2")
    garanti_endret = klausul("U1-ferdighus-egen-tomt.md", "15.2")
    feil = []

    for kl, begrep in [(dagmulkt, "kj:Dagmulkt"), (garanti, "kj:Garanti"), (garanti_endret, "kj:Garanti")]:
        f = k.hent_fakta(kl, begrep)
        vis(f"hent_fakta {kl.nummer} {begrep}", f)
        if not er_ordrett(f.sitat, kl.tekst):
            feil.append(f"fakta-sitat i {kl.nummer} er ikke ordrett")

    l12 = [ledd(a.lov, "12", 3), ledd(a.lov, "12", 1)]
    tekst_for = {x.id: x.tekst for x in l12}
    utkast = k.skriv_funn(garanti_endret, l12, "STRIDER_MOT_LOV", [])
    vis("skriv_funn 15.2", utkast)
    for pa in utkast.pastander or []:
        if not er_ordrett(pa.sitat.tekst, tekst_for[pa.sitat.ledd_id]):
            feil.append(f"funn-sitat ikke ordrett: {pa.sitat.tekst}")

    if not a.uten_eskaler:
        e = k.eskaler([garanti, garanti_endret], l12,
                      "Punkt 15.2 erstatter 7.1.2. Strider garantiens løpetid mot loven?")
        vis("eskaler 7.1.2 + 15.2", e)
        for s in e.sitater or []:
            if not er_ordrett(s.tekst, tekst_for[s.ledd_id]):
                feil.append(f"eskalering-sitat ikke ordrett: {s.tekst}")

    print("\n=== kall")
    for c in k.kall:
        print(f"{c.rolle:8} {c.modell:30} forsøk {c.forsok} {c.sekunder:5.1f} s  ${c.kostnad_usd}")
    print(f"Sum: ${k.kostnad_usd:.5f}")
    print("Feil:", feil or "ingen")


if __name__ == "__main__":
    main()
