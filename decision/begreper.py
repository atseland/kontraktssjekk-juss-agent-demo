"""Begrepene klassifiseringen spør om.

schema/ har bare ID-ene til begrepene (enumet `Begrep` i schema/python/fakta.py), ikke
pref_label, alt_labels eller lovforankring. Til det leses ontologien som data
(ontology/kontraktsjuss.linkml.yaml, enumet `Begrep`). AVVIK: `ontology` står ikke i
`kan_kalle` for decision i docs/moduler.yaml, og modulkartet sier «alternativer fra schema/».
Riktig løsning er at scripts/generer-schema også genererer etikettene inn i schema/; da
byttes denne fila ut. Kalleren kan allerede nå gi begrepene til JevKlient(begreper=…).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

ONTOLOGI = Path(__file__).resolve().parents[1] / "ontology" / "kontraktsjuss.linkml.yaml"


@dataclass(frozen=True)
class Begrepsinfo:
    id: str                                   # BegrepId, f.eks. kj:Dagmulkt
    pref_label: str
    alt_labels: list[str] = field(default_factory=list)
    bredere: str | None = None
    lov: str | None = None                    # f.eks. «buofl § 18»
    definisjon: str | None = None
    pakrevd_i: list[str] = field(default_factory=list)


def last_begreper(sti: Path = ONTOLOGI) -> list[Begrepsinfo]:
    data = yaml.safe_load(sti.read_text(encoding="utf-8"))
    verdier = data["enums"]["Begrep"]["permissible_values"]
    ut = []
    for navn, v in verdier.items():
        v = v or {}
        ann = v.get("annotations") or {}
        pakrevd = ann.get("pakrevd_i")
        ut.append(Begrepsinfo(
            id=v.get("meaning") or f"kj:{navn}",
            pref_label=v.get("title") or navn,
            alt_labels=list(v.get("aliases") or []),
            bredere=f"kj:{v['is_a']}" if v.get("is_a") else None,
            lov=ann.get("lov"),
            definisjon=v.get("description"),
            pakrevd_i=[pakrevd] if isinstance(pakrevd, str) else list(pakrevd or []),
        ))
    return ut
