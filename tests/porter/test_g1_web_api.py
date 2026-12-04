"""G1 web → api. Typer B (skjema) og D (forbruker/leverandør).

Krav til implementasjonen:
  - api/__init__.py eksporterer `app` (FastAPI).
  - app.openapi() har alle operasjonene i contracts/api.openapi.yaml, med
      * de samme parameterne (navn og plassering: path/query)
      * ingen påkrevde felt i forespørselen som kontrakten ikke krever
      * de samme suksesskodene, med samme medietype og samme komponentskjema i svaret
  - web/src/kontrakt/api.ts er generert fra contracts/api.openapi.yaml og bærer stempelet.
"""
import pytest

from _hjelp import KONTRAKTER, attr_eller_xfail, fil_eller_xfail, les_yaml, modul_eller_xfail, sjekk_stempel

KONTRAKT = les_yaml("api.openapi.yaml")
METODER = {"get", "post", "put", "patch", "delete"}
OPERASJONER = [(sti, m) for sti, ops in KONTRAKT["paths"].items() for m in ops if m in METODER]


def _faktisk():
    app = attr_eller_xfail(modul_eller_xfail("api"), "app")
    return app.openapi()


def _skjema(s: dict, spec: dict) -> dict:
    while "$ref" in s:
        s = spec["components"]["schemas"][s["$ref"].rsplit("/", 1)[1]]
    return s


def _paakrevde_felt(op: dict, spec: dict) -> set:
    for innhold in op.get("requestBody", {}).get("content", {}).values():
        return set(_skjema(innhold.get("schema", {}), spec).get("required", []))
    return set()


def _parametre(op: dict, spec: dict) -> set:
    ut = set()
    for p in op.get("parameters", []):
        if "$ref" in p:
            p = spec["components"]["parameters"][p["$ref"].rsplit("/", 1)[1]]
        ut.add((p["name"], p["in"]))
    return ut


def _svar(op: dict) -> dict:
    """{statuskode: {medietype: komponentnavn eller skjematype}} for 2xx."""
    ut = {}
    for kode, svar in op.get("responses", {}).items():
        if not str(kode).startswith("2"):
            continue
        ut[str(kode)] = {}
        for medie, innhold in svar.get("content", {}).items():
            s = innhold.get("schema", {})
            if s.get("type") == "array":
                s = s.get("items", {})
                prefiks = "[]"
            else:
                prefiks = ""
            ut[str(kode)][medie] = (s["$ref"].rsplit("/", 1)[1] if "$ref" in s else s.get("type")) + prefiks
    return ut


@pytest.mark.parametrize("sti,metode", OPERASJONER, ids=[f"{m.upper()} {s}" for s, m in OPERASJONER])
def test_api_tilbyr_operasjonen(sti, metode):
    faktisk = _faktisk()
    assert sti in faktisk["paths"], f"api mangler {sti}"
    assert metode in faktisk["paths"][sti], f"api mangler {metode.upper()} {sti}"
    op, kop = faktisk["paths"][sti][metode], KONTRAKT["paths"][sti][metode]
    ekstra = _paakrevde_felt(op, faktisk) - _paakrevde_felt(kop, KONTRAKT)
    assert not ekstra, f"{metode.upper()} {sti} krever felt som kontrakten ikke krever: {ekstra}"
    assert _parametre(op, faktisk) >= _parametre(kop, KONTRAKT), "parameterne er ikke som i kontrakten"
    assert _svar(op) == _svar(kop), f"svar: faktisk {_svar(op)}, kontrakten {_svar(kop)}"


def test_web_typer_er_generert_fra_kontrakten():
    sjekk_stempel(fil_eller_xfail("web/src/kontrakt/api.ts"), KONTRAKTER / "api.openapi.yaml")
