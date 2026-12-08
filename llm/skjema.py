"""JSON-skjemaene modellen svarer etter (verktøyenes input_schema), og sjekkene av svarene.

Fakta-skjemaet lages fra Pydantic-klassen for begrepet (schema/python/fakta.py). Alle felt er påkrevd,
og felt som kan mangle, er nullable, så modellen må skrive null i stedet for å utelate dem.
klausul_id og begrep fylles inn av koden, ikke av modellen.
"""
from __future__ import annotations

import re
from typing import Any

from schema.python import fakta as F
from schema.python.kontrakt import Alvorlighet, Vurdering

LEDD_ID = re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
_BEHOLD = {"type", "enum", "description", "minimum", "maximum", "items", "properties", "required", "anyOf"}
_FRA_KODEN = {"klausul_id", "begrep"}


class IngenFaktaklasse(ValueError):
    """Begrepet har ingen Fakta-klasse i ontologien (f.eks. kj:Frist), så det er ingenting å hente ut."""


def faktaklasse(begrep: str) -> type[F.Fakta]:
    navn = begrep.removeprefix("kj:")
    klasse = getattr(F, f"{navn}Fakta", None)
    if not (isinstance(klasse, type) and issubclass(klasse, F.Fakta)) or klasse is F.Fakta:
        raise IngenFaktaklasse(f"{begrep} har ingen Fakta-klasse i ontologien")
    return klasse


def begrepstittel(begrep: str) -> str:
    navn = begrep.removeprefix("kj:")
    for b in F.Begrep:
        if b.value == navn:
            return b.name.replace("_", " ")
    return navn


def _rens(node: Any, defs: dict) -> Any:
    if isinstance(node, list):
        return [_rens(n, defs) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return _rens(defs[node["$ref"].split("/")[-1]], defs)
    ut = {k: _rens(v, defs) for k, v in node.items() if k in _BEHOLD}
    if "properties" in node:
        ut["properties"] = {k: _rens(v, defs) for k, v in node["properties"].items()}
    # anyOf [X, null] → X med null i type (eller i enum), som modeller følger lettere.
    alternativer = ut.get("anyOf")
    if alternativer and len(alternativer) == 2 and {"type": "null"} in alternativer:
        x = dict(next(a for a in alternativer if a != {"type": "null"}))
        if "enum" in x:
            x["enum"] = [*x["enum"], None]
        x["type"] = [x["type"], "null"] if isinstance(x.get("type"), str) else ["string", "null"]
        del ut["anyOf"]
        ut = {**x, **ut}
    return ut


def fakta_skjema(klasse: type[F.Fakta]) -> dict:
    s = klasse.model_json_schema()
    defs = s.get("$defs", {})
    egenskaper = {k: _rens(v, defs) for k, v in s["properties"].items() if k not in _FRA_KODEN}
    return {"type": "object", "properties": egenskaper, "required": list(egenskaper),
            "additionalProperties": False}


def kontraktsfakta_skjema() -> dict:
    from schema.python.kontrakt import Kontraktsfakta

    s = Kontraktsfakta.model_json_schema()
    defs = s.get("$defs", {})
    egenskaper = {k: _rens(v, defs) for k, v in s["properties"].items() if k != "kontrakt_id"}
    return {"type": "object", "properties": egenskaper, "required": list(egenskaper),
            "additionalProperties": False}


def _sitat_skjema(ledd_ider: list[str]) -> dict:
    ledd_id: dict = {"type": "string", "description": "ID-en til leddet sitatet er hentet fra"}
    if ledd_ider:
        ledd_id["enum"] = ledd_ider
    return {"type": "object", "additionalProperties": False, "required": ["ledd_id", "tekst"],
            "properties": {"ledd_id": ledd_id,
                           "tekst": {"type": "string", "description": "Ordrett utdrag av leddets tekst"}}}


def funn_skjema(ledd_ider: list[str]) -> dict:
    return {
        "type": "object", "additionalProperties": False,
        "required": ["begrunnelse", "forslag_tekst", "alvorlighet", "pastander"],
        "properties": {
            "begrunnelse": {"type": "string"},
            "forslag_tekst": {"type": ["string", "null"]},
            "alvorlighet": {"type": "string", "enum": [a.value for a in Alvorlighet]},
            "pastander": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["tekst", "sitat"],
                "properties": {"tekst": {"type": "string"}, "sitat": _sitat_skjema(ledd_ider)}}},
        },
    }


def eskalering_skjema(ledd_ider: list[str]) -> dict:
    return {
        "type": "object", "additionalProperties": False,
        "required": ["vurdering", "begrunnelse", "sitater", "usikker"],
        "properties": {
            "vurdering": {"type": "string", "enum": [v.value for v in Vurdering]},
            "begrunnelse": {"type": "string"},
            "sitater": {"type": "array", "items": _sitat_skjema(ledd_ider)},
            "usikker": {"type": "boolean"},
        },
    }


def _verdi(obj: Any, navn: str) -> Any:
    return obj.get(navn) if isinstance(obj, dict) else getattr(obj, navn, None)


def valider_sitater(sitater: list, tillatte_ledd: set[str]) -> None:
    """ValueError hvis et sitat har ledd_id utenfor tillatte_ledd, feil format eller tom tekst."""
    for s in sitater:
        ledd_id = _verdi(s, "ledd_id")
        if not isinstance(ledd_id, str) or not LEDD_ID.match(ledd_id):
            raise ValueError(f"Sitatet har ugyldig ledd_id {ledd_id!r}")
        if ledd_id not in tillatte_ledd:
            raise ValueError(f"Sitatet viser til {ledd_id}, som ikke var blant leddene modellen fikk")
        if not (_verdi(s, "tekst") or "").strip():
            raise ValueError(f"Sitatet fra {ledd_id} er tomt")


_ANFORSEL = str.maketrans({c: '"' for c in "«»“”„‟\"'‘’‚‛"})
_BINDESTREK = str.maketrans({c: "-" for c in "‐‑‒–—―−"})


def normaliser(tekst: str) -> str:
    """Samme normalisering som verify/ (docs §4): mellomrom, anførselstegn og bindestreker."""
    return " ".join(tekst.translate(_ANFORSEL).translate(_BINDESTREK).split())


def er_ordrett(utdrag: str, kilde: str) -> bool:
    return normaliser(utdrag) in normaliser(kilde)
