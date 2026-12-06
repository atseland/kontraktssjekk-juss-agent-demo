"""Begrepene fra ontologien og koblingen begrep → ledd (tabellen begrep_ledd).

Ontologien (ontology/kontraktsjuss.linkml.yaml, enum Begrep) har ingen `regulert_av` per ledd,
bare en fritekst-annotasjon `lov`, f.eks. «buofl §§ 10–11, 17» eller «buofl § 41 sjette ledd».
Den tolkes her: en paragraf uten ledd betyr alle leddene i paragrafen.

I tillegg kommer MANUELT under: de sentrale begrepene i buofl, lest mot lovteksten. Der
ontologien er smalere (Mangel §§ 25, 30), utvider tabellen (§§ 25–33). Begge kildene får
kilde = "manuelt" i begrep_ledd (docs/kontrakter.md §6: manuelt | foreslatt), fordi begge er
håndlaget. Koblinger en modell foreslår senere, skal ha kilde = "foreslatt".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ingest.henvisninger import LEDDFRASE, PARAGRAFER, _ordenstall, _paragrafer
from ingest.lovdata import LOVER, lag_ledd_id

ONTOLOGI = Path(__file__).resolve().parent.parent / "ontology" / "kontraktsjuss.linkml.yaml"
BUOFL = "LOV-1997-06-13-43"

# Begrep → buofl-henvisninger, på samme form som ontologiens `lov`-annotasjon.
MANUELT: dict[str, list[str]] = {
    "kj:Dagmulkt": ["§ 18"],
    "kj:Garanti": ["§ 12"],
    "kj:Forskudd": ["§ 47"],
    "kj:Betaling": ["§ 46"],
    "kj:Overtakelse": ["§§ 14–15"],
    "kj:Mangel": ["§§ 25–33"],
    "kj:Tilbakehold": ["§ 31"],
    "kj:Endring": ["§ 9"],
    "kj:Prisoverslag": ["§ 41 tredje og fjerde ledd"],
    "kj:Prisstigning": ["§ 41 sjette ledd"],
    "kj:Avbestilling": ["§§ 52–54"],
    "kj:Frist": ["§§ 10–11"],
}


@dataclass
class Begrep:
    id: str
    pref_label: str
    alt_labels: list[str] = field(default_factory=list)
    bredere: str | None = None
    pakrevd_i: list[str] = field(default_factory=list)
    lov: str = ""


def les_begreper(fil: Path = ONTOLOGI) -> list[Begrep]:
    data = yaml.safe_load(fil.read_text(encoding="utf-8"))
    ut = []
    for navn, v in data["enums"]["Begrep"]["permissible_values"].items():
        ann = v.get("annotations") or {}
        pakrevd = ann.get("pakrevd_i")
        ut.append(Begrep(
            id=v.get("meaning", f"kj:{navn}"),
            pref_label=v.get("title", navn),
            alt_labels=list(v.get("aliases") or []),
            bredere=f"kj:{v['is_a']}" if v.get("is_a") else None,
            pakrevd_i=[pakrevd] if isinstance(pakrevd, str) else list(pakrevd or []),
            lov=str(ann.get("lov", "")),
        ))
    return ut


def tolk_lovhenvisning(tekst: str, ledd_i: dict[tuple[str, str], list[int]],
                       standard_lov: str = BUOFL) -> list[str]:
    """«buofl §§ 10–11, 17» → LeddId-er. Ukjent paragraf eller ledd er en feil."""
    kort = {k.kort: k.id for k in LOVER}
    forste = tekst.split()[0] if tekst.split() else ""
    lov_id = kort.get(forste, standard_lov)
    finnes = {p for (lov, p) in ledd_i if lov == lov_id}
    ut: list[str] = []
    for m in PARAGRAFER.finditer(tekst):
        paragrafer = _paragrafer(m.group(1), finnes)
        lm = LEDDFRASE.match(tekst, m.end() + len(tekst[m.end():]) - len(tekst[m.end():].lstrip()))
        for i, p in enumerate(paragrafer):
            if (lov_id, p) not in ledd_i:
                raise ValueError(f"{tekst!r}: {lov_id} § {p} finnes ikke")
            nr = _ordenstall(lm.group(1)) if lm and i == len(paragrafer) - 1 else ledd_i[(lov_id, p)]
            for n in nr:
                if n not in ledd_i[(lov_id, p)]:
                    raise ValueError(f"{tekst!r}: {lov_id} § {p} ledd {n} finnes ikke")
                ut.append(lag_ledd_id(lov_id, p, n))
    if not ut and re.search(r"§", tekst):
        raise ValueError(f"Fant ingen ledd i {tekst!r}")
    return ut


def begrep_ledd(begreper: list[Begrep], ledd_i: dict[tuple[str, str], list[int]]) -> list[tuple[str, str, str]]:
    """(begrep_id, ledd_id, kilde) fra ontologien og MANUELT, uten duplikater."""
    par: dict[tuple[str, str], str] = {}
    for b in begreper:
        if b.lov:
            for ledd_id in tolk_lovhenvisning(b.lov, ledd_i):
                par.setdefault((b.id, ledd_id), "manuelt")
    kjente = {b.id for b in begreper}
    for begrep_id, henvisninger in MANUELT.items():
        if begrep_id not in kjente:
            raise ValueError(f"{begrep_id} i ingest/begreper.py MANUELT finnes ikke i ontologien")
        for h in henvisninger:
            for ledd_id in tolk_lovhenvisning(h, ledd_i):
                par.setdefault((begrep_id, ledd_id), "manuelt")
    return [(b, ledd_id, kilde) for (b, ledd_id), kilde in par.items()]
