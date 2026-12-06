"""Felles konstanter og validering mot contracts/api.openapi.yaml for testene i tests/api."""
from __future__ import annotations

from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.jsonschema import DRAFT202012

ROT = Path(__file__).resolve().parents[2]
KONTRAKT = yaml.safe_load((ROT / "contracts" / "api.openapi.yaml").read_text(encoding="utf-8"))

BUOFL = "LOV-1997-06-13-43"
LEDD_18_1 = f"{BUOFL}/§18/1"
LEDD_18_2 = f"{BUOFL}/§18/2"
LEDD_18_3 = f"{BUOFL}/§18/3"
LEDD_12_1 = f"{BUOFL}/§12/1"
TEKST_18_2 = "Dagmulkta skal vere 1 promille av det samla vederlaget, dersom ikkje høgare mulkt er avtalt."

KJORING_FERDIG = "01JF3K7Q2M8V4X6Z9B1C3D5E70"
KJORING_PAAGAAR = "01JF3K7Q2M8V4X6Z9B1C3D5E71"
KONTRAKT_ID = "01JF3K7Q2M8V4X6Z9B1C3D5E7G"
FUNN_1 = "01JF3K7Q2M8V4X6Z9B1C3D5E80"
FUNN_2 = "01JF3K7Q2M8V4X6Z9B1C3D5E81"
FUNN_3 = "01JF3K7Q2M8V4X6Z9B1C3D5E82"


def valider(komponent: str | None, data, liste: bool = False, skjema: dict | None = None):
    """Valider et svar mot contracts/api.openapi.yaml (komponent eller et vilkårlig skjema)."""
    uri = "urn:kontrakt:openapi"
    reg = Registry().with_resource(uri, DRAFT202012.create_resource(KONTRAKT))
    if skjema is None:
        skjema = {"$ref": f"{uri}#/components/schemas/{komponent}"}
        if liste:
            skjema = {"type": "array", "items": skjema}
    Draft202012Validator(skjema, registry=reg).validate(data)


def valider_problem(svar, status: int):
    assert svar.status_code == status, svar.text
    assert svar.headers["content-type"].startswith("application/problem+json")
    assert svar.headers["schema-versjon"]
    valider(None, svar.json(), skjema=KONTRAKT["components"]["responses"]["Feil"]["content"]
            ["application/problem+json"]["schema"])
    assert svar.json()["status"] == status
