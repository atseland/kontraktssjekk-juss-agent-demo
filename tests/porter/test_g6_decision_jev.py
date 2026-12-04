"""G6 decision → Jev (Opper /v3/compat/decisions). Typer C og E.

Krav til implementasjonen (decision/__init__.py):
  - Kildetekst: rå kildetekst. Kan bare lages med Kildetekst.fra_klausul(klausul) eller
    Kildetekst.fra_ledd(ledd), som leser bare .id og .tekst. Kildetekst("…") gir TypeError.
    Slik kommer det aldri LLM-oppsummeringer inn i Jev.
  - MAPPING: en DecisionMapping (contracts/protocols.py).
      til_foresporsel tar bare Kildetekst og gir en forespørsel som validerer mot
      decide.schema.json#/$defs/foresporsel. En str gir TypeError.
      fra_svar gir en Beslutning som dict. Den validerer mot Beslutning i api.openapi.yaml
      og følger x-regler og x-testtilfeller i decide.schema.json.
"""
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from _hjelp import attr_eller_xfail, les_json, les_yaml, modul_eller_xfail, openapi_validator

SKJEMA = les_json("decide.schema.json")
FORESPORSEL = Draft202012Validator({**SKJEMA["$defs"]["foresporsel"], "$defs": SKJEMA["$defs"]})
BESLUTNING = openapi_validator(les_yaml("api.openapi.yaml"), "Beslutning")
MODELL = "typesafe/jev-1.14.0"
SPORSMAL = [{"type": "predicate", "name": "stotter", "instructions": "Støtter teksten påstanden?"}]
KLAUSUL = SimpleNamespace(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G/4.2", tekst="Dagmulkt utgjør 0,5 promille av vederlaget per dag.")
LEDD = SimpleNamespace(id="LOV-1997-06-13-43/§18/2", tekst="Dagmulkta skal vere 1 promille av det samla vederlaget, dersom ikkje høgare mulkt er avtalt.")


def _decision():
    return modul_eller_xfail("decision")


def test_kildetekst_kan_ikke_lages_av_fri_tekst():
    kt = attr_eller_xfail(_decision(), "Kildetekst")
    with pytest.raises(TypeError):
        kt("en oppsummering fra en LLM")
    assert kt.fra_klausul(KLAUSUL) is not None
    assert kt.fra_ledd(LEDD) is not None


@pytest.mark.parametrize("kilde", [KLAUSUL, LEDD], ids=["klausul", "ledd"])
def test_foresporsel_validerer(kilde):
    d = _decision()
    kt, mapping = attr_eller_xfail(d, "Kildetekst"), attr_eller_xfail(d, "MAPPING")
    lag = kt.fra_klausul if kilde is KLAUSUL else kt.fra_ledd
    foresporsel = mapping.til_foresporsel("STOTTER_PASTAND", lag(kilde), SPORSMAL, MODELL)
    feil = next(FORESPORSEL.iter_errors(foresporsel), None)
    assert feil is None, feil and feil.message
    assert kilde.tekst in foresporsel["input"], "input skal inneholde kildeteksten ordrett"
    assert foresporsel["model"] == MODELL


def test_foresporsel_avviser_str():
    mapping = attr_eller_xfail(_decision(), "MAPPING")
    with pytest.raises(TypeError):
        mapping.til_foresporsel("STOTTER_PASTAND", "rå streng", SPORSMAL, MODELL)


@pytest.mark.parametrize("tilfelle", SKJEMA["x-testtilfeller"], ids=lambda t: t["navn"])
def test_svar_tolkes_som_i_kontrakten(tilfelle):
    mapping = attr_eller_xfail(_decision(), "MAPPING")
    b = mapping.fra_svar(tilfelle["type"], tilfelle["svar"], tilfelle["terskel"], MODELL)
    feil = next(BESLUTNING.iter_errors(b), None)
    assert feil is None, f"ikke en gyldig Beslutning: {feil.message}"
    assert b["type"] == tilfelle["type"] and b["terskel"] == tilfelle["terskel"] and b["modell"] == MODELL
    f = tilfelle["forventet"]
    assert b["utfall"] == f["utfall"]
    assert b["valgt"] == f["valgt"]
    assert b["konfidens"] == pytest.approx(f["konfidens"], abs=1e-9)
    if "sannsynligheter" in f:
        assert b.get("sannsynligheter") == f["sannsynligheter"]
