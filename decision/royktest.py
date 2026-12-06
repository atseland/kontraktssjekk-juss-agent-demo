"""Røyktest mot ekte Opper: klassifiser, velg_ledd, vurder og stotter på noen få klausuler.

    uv run python -m decision.royktest --lov kilder/lov/buofl.txt

Koster ca. $0.001 totalt (Jev, ca. $0.00002–0.0003 per kall). Lovteksten er én linje per
ledd, «§ 18 (2) …» (lages av `uv run scripts/hent-kilder`). Hver metode kjøres med
instruksjonen i JevKlient (A) og med en enklere formulering (B) på samme input, så man
ser hvordan formuleringen påvirker sannsynlighetene. Svarene caches ikke mellom kjøringer.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from decision.kildetekst import Kildetekst
from decision.klient import VURDERINGER, JevKlient, _begrepstekst
from schema.python.kontrakt import Anker, Kandidat, Klausul, Ledd, Playbookregel

ROT = Path(__file__).resolve().parents[1]
LOV_ID = "LOV-1997-06-13-43"
ULID = "01JF3K7Q2M8V4X6Z9B1C3D5E7G"


def les_lov(sti: Path) -> dict[str, Ledd]:
    ut = {}
    for linje in sti.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^§ (\d+ ?[a-z]?) \((\d+)\) (.+)$", linje.strip()):
            par, nr = m.group(1).replace(" ", ""), int(m.group(2))
            lid = f"{LOV_ID}/§{par}/{nr}"
            ut[lid] = Ledd(id=lid, lov_id=LOV_ID, lov_kort="buofl", paragraf=par, ledd_nr=nr, tekst=m.group(3),
                           url=f"https://lovdata.no/lov/1997-06-13-43/§{par}")
    return ut


def les_klausul(fil: str, nummer: str) -> Klausul:
    tekst = (ROT / "samples" / "contracts" / fil).read_text(encoding="utf-8")
    m = re.search(r"^\*\*" + re.escape(nummer) + r"(?: [^*]*)?\*\*\s*(.+)$", tekst, re.MULTILINE)
    if not m:
        sys.exit(f"Fant ikke klausul {nummer} i {fil}")
    return Klausul(id=f"{ULID}/{nummer}", nummer=nummer, tekst=m.group(1).strip(), anker=Anker(fra_avsnitt=0, til_avsnitt=0))


def vis(tittel: str, b) -> None:
    ss = ", ".join(f"{s.alternativ}={s.sannsynlighet:.2f}" for s in (b.sannsynligheter or []))
    print(f"  {tittel}: valgt={b.valgt} konfidens={b.konfidens:.2f} utfall={b.utfall} | {ss}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lov", type=Path, default=ROT / "kilder" / "lov" / "buofl.txt")
    args = ap.parse_args()
    lov = les_lov(args.lov)
    k = JevKlient()
    regel = Playbookregel(id="P-DM-01", begrep="kj:Dagmulkt", alvorlighet="middels",
                          beskrivelse="Dagmulkt skal ikke ha tak under 10 % av vederlaget")
    klausuler = {
        "dagmulkt U4 7.3 (210 kr/dag)": (les_klausul("U4-mindre-arbeid-under-2G.md", "7.3"), ["18/1", "18/2", "18/3"]),
        "dagmulkt U1 10.3 (4 850 kr/dag)": (les_klausul("U1-ferdighus-egen-tomt.md", "10.3"), ["18/1", "18/2", "18/3"]),
        "betaling U1 6.4.1": (les_klausul("U1-ferdighus-egen-tomt.md", "6.4.1"), ["46/1", "47/1"]),
    }
    kandidat_ider = ["17/1", "18/1", "18/2", "18/3", "19/1", "46/1", "47/1", "12/3"]
    kandidater = [Kandidat(ledd=lov[f"{LOV_ID}/§{i}"], kilder=["bm25"], score=1.0) for i in kandidat_ider]
    utvalgte_begreper = [b for b in k.begreper if b.id in {"kj:Dagmulkt", "kj:Frist", "kj:Betaling",
                                                             "kj:Forskudd", "kj:Overtakelse", "kj:Erstatning"}]

    for navn, (klausul, relevante) in klausuler.items():
        nr = klausul.nummer
        ledd = [lov[f"{LOV_ID}/§{r}"] for r in relevante]
        print(f"\n== {navn}: {klausul.tekst[:90]}…")
        vis("klassifiser A", k.klassifiser(klausul))
        vis("klassifiser B (bare «Handler klausulen om …?», uten alias)", k._beslutt(
            "KLASSIFISER_BEGREP", Kildetekst.fra_klausul(klausul),
            [{"type": "predicate", "name": b.id, "instructions": f"Handler klausulen om {b.pref_label.lower()}?"}
             for b in utvalgte_begreper]))
        vis("velg_ledd A", k.velg_ledd(klausul, kandidater))
        kilde = Kildetekst.fra_klausul(klausul)
        for c in kandidater:
            kilde = kilde + Kildetekst.fra_ledd(c.ledd)
        vis("velg_ledd B («Er lovleddet relevant for klausulen?»)", k._beslutt("VELG_LEDD", kilde, [
            {"type": "predicate", "name": c.ledd.id,
             "instructions": f"Er lovleddet [{c.ledd.id}] relevant for klausulen [{nr}]?"} for c in kandidater]))
        vis("vurder A (regelen i AVVIK-beskrivelsen)", k.vurder(klausul, ledd, [regel]))
        vis("vurder A0 (uten regler)", k.vurder(klausul, ledd, []))
        vk = Kildetekst.fra_klausul(klausul)
        for lv in ledd:
            vk = vk + Kildetekst.fra_ledd(lv)
        vis("vurder B (uten beskrivelser av valgene)", k._beslutt("VURDER_SAMSVAR", vk, [
            {"type": "choice", "name": "vurdering",
             "instructions": f"Er klausulen [{nr}] i samsvar med lovleddene?",
             "choices": [{"value": v} for v in ["SAMSVAR", "STRIDER_MOT_LOV", "AVVIK_PLAYBOOK", "KAN_IKKE_AVGJORES"]]}]))
        vis("vurder C (regelen i instruksjonen, slik første versjon gjorde)", k._beslutt("VURDER_SAMSVAR", vk, [
            {"type": "choice", "name": "vurdering",
             "instructions": f"Vurder klausulen [{nr}] mot lovleddene. Bustadoppføringslova kan ikke fravikes "
                             f"til skade for forbrukeren. Byråets regler: {regel.id}: {regel.beskrivelse}.",
             "choices": [{"value": v, "description": d} for v, d in VURDERINGER.items()]}]))

    print("\n== stotter mot § 18 (2)")
    l182 = lov[f"{LOV_ID}/§18/2"]
    pastander = {
        "sann": "Dagmulkten skal være minst en halv prosent av grunnbeløpet i folketrygden.",
        "sann, omskrevet": "Dagmulkt kan kreves i høyst 100 dager.",
        "usann": "Dagmulkt kan kreves i høyst 60 dager.",
        "usann, fra annet ledd": "Forbrukeren kan kreve dagmulkt uten hensyn til økonomisk tap.",
    }
    for navn, p in pastander.items():
        vis(f"stotter A, {navn}", k.stotter(l182, p))
        vis(f"stotter B, {navn} (uten «bare hvis …»)", k._beslutt("STOTTER_PASTAND", Kildetekst.fra_ledd(l182), [
            {"type": "predicate", "name": "stotter",
             "instructions": f"Støtter lovleddet [{l182.id}] påstanden «{p}»?"}]))

    print(f"\nKall: {len([c for c in k.teller.kall if not c.fra_cache])}, "
          f"kostnad: ${k.teller.sum_usd:.6f}, begreper i ontologien: {len(k.begreper)} "
          f"({_begrepstekst(k.begreper[0])[:60]}…)")


if __name__ == "__main__":
    main()
