"""G9 ontology/contracts → schema (genererte typer). Type B.

Krav til implementasjonen:
  - schema/python/kontrakt.py (Pydantic v2), schema/ts/kontrakt.ts og
    schema/jsonschema/kontrakt.schema.json er generert fra contracts/schema.linkml.yaml,
    bærer stempelet og har alle klassene derfra.
  - schema/shacl/kontrakt.shacl.ttl er generert fra samme kilde (stempel).
  - Pydantic-klassene og JSON Schema-et godtar de gyldige og avviser de ugyldige
    eksemplene i contracts/eksempler.yaml. Det fanger felt som har falt ut i genereringen.
  - schema/python/fakta.py er generert fra ontology/kontraktsjuss.linkml.yaml (stempel).
"""
import json
import re

import pytest
from jsonschema import Draft202012Validator
from linkml_runtime.utils.schemaview import SchemaView

from _hjelp import KONTRAKTER, fil_eller_xfail, les_yaml, sjekk_stempel, typer

KILDE = KONTRAKTER / "schema.linkml.yaml"
KLASSER = sorted(c for c in SchemaView(str(KILDE)).all_classes() if c != "Anything")
EKSEMPLER = les_yaml("eksempler.yaml")
GENERERT = {
    "python": ("schema/python/kontrakt.py", r"^class {}\b"),
    "ts": ("schema/ts/kontrakt.ts", r"^export (interface|type|class) {}\b"),
    "jsonschema": ("schema/jsonschema/kontrakt.schema.json", r'"{}"\s*:'),
    "shacl": ("schema/shacl/kontrakt.shacl.ttl", r"\b{}\b"),
}


@pytest.mark.parametrize("sprak", sorted(GENERERT))
def test_generert_fra_kontrakten(sprak):
    sti, moenster = GENERERT[sprak]
    fil = fil_eller_xfail(sti)
    sjekk_stempel(fil, KILDE)
    tekst = fil.read_text(encoding="utf-8")
    mangler = [k for k in KLASSER if not re.search(moenster.format(k), tekst, re.M)]
    assert not mangler, f"{sti} mangler {mangler}"


@pytest.mark.parametrize("klasse", sorted(EKSEMPLER))
def test_pydantic_godtar_og_avviser_eksemplene(klasse):
    modell = getattr(typer(), klasse)
    for eks in EKSEMPLER[klasse]["gyldig"]:
        modell.model_validate(eks)
    for eks in EKSEMPLER[klasse]["ugyldig"]:
        with pytest.raises(Exception):  # noqa: B017  pydantic.ValidationError
            modell.model_validate(eks)


@pytest.mark.parametrize("klasse", sorted(EKSEMPLER))
def test_jsonschema_godtar_og_avviser_eksemplene(klasse):
    skjema = json.loads(fil_eller_xfail("schema/jsonschema/kontrakt.schema.json").read_text(encoding="utf-8"))
    v = Draft202012Validator({"$ref": f"#/$defs/{klasse}", "$defs": skjema["$defs"]})
    for eks in EKSEMPLER[klasse]["gyldig"]:
        feil = next(v.iter_errors(eks), None)
        assert feil is None, f"gyldig {klasse} avvist: {feil.message}"
    for eks in EKSEMPLER[klasse]["ugyldig"]:
        assert not v.is_valid(eks), f"ugyldig {klasse} godtatt: {eks}"


def test_fakta_er_generert_fra_ontologien():
    kilde = fil_eller_xfail("ontology/kontraktsjuss.linkml.yaml")
    sjekk_stempel(fil_eller_xfail("schema/python/fakta.py"), kilde)
