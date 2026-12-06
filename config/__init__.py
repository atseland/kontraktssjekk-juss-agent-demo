"""Innstillinger for alle Python-modulene.

Rekkefølge, sist vinner: config/settings.json → config/settings.local.json → miljøvariabler
JUSS_<SEKSJON>__<NØKKEL> (f.eks. JUSS_TJENESTER__POSTGRES_URL, JUSS_MODELLER__ESKALER).

    from config import innstillinger, opper_nokkel
    innstillinger()["modeller"]["beslutning"]

Opper-nøkkelen står aldri i en fil. opper_nokkel() leser OPPER_API_KEY, ellers macOS-nøkkelringen.
Ikke skriv den ut eller logg den.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
from functools import cache
from pathlib import Path

MAPPE = Path(__file__).resolve().parent


def _flett(mal: dict, over: dict) -> dict:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(mal.get(k), dict):
            _flett(mal[k], v)
        else:
            mal[k] = v
    return mal


@cache
def _last() -> dict:
    data = json.loads((MAPPE / "settings.json").read_text(encoding="utf-8"))
    lokal = MAPPE / "settings.local.json"
    if lokal.exists():
        _flett(data, json.loads(lokal.read_text(encoding="utf-8")))
    for navn, verdi in os.environ.items():
        if not navn.startswith("JUSS_") or "__" not in navn:
            continue
        seksjon, nokkel = navn[len("JUSS_"):].lower().split("__", 1)
        if isinstance(data.get(seksjon), dict):
            data[seksjon][nokkel] = verdi
    return data


def innstillinger() -> dict:
    """En kopi av innstillingene, så ingen endrer dem for andre."""
    return copy.deepcopy(_last())


@cache
def opper_nokkel() -> str:
    oppsett = _last()["opper"]["nokkel"]
    if nokkel := os.environ.get(oppsett["miljovariabel"]):
        return nokkel
    r = subprocess.run(["security", "find-generic-password", "-s", oppsett["keychain_tjeneste"], "-w"],
                       capture_output=True, text=True, check=False)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError(f"Fant ikke Opper-nøkkelen: sett {oppsett['miljovariabel']} eller legg den i "
                           f"nøkkelringen (tjeneste {oppsett['keychain_tjeneste']}).")
    return r.stdout.strip()
