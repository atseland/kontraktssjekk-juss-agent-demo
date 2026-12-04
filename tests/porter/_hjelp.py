"""Hjelpere for porttestene. LÅST.

xfail og implementert.yaml:
  Så lenge en leveranse (en modul som "api", eller en sti som "web/src/kontrakt/api.ts")
  ikke står i tests/porter/implementert.yaml, gir manglende modul, eksport eller fil
  xfail «ikke implementert». Når den står der, er alt som mangler en vanlig feil.
  Slik kan ikke en ferdig modul miste grensesnittet sitt uten rød port.
  implementert.yaml er låst: agenten foreslår tillegg i tests/porter-forslag/.
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import inspect
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
KONTRAKTER = ROT / "contracts"
IMPLEMENTERT_FIL = Path(__file__).with_name("implementert.yaml")
if str(ROT) not in sys.path:
    sys.path.insert(0, str(ROT))

# Virker i kommentarer (kontrakt-sha256: <hash>) og i JSON ("kontrakt-sha256": "<hash>").
STEMPEL = re.compile(r"kontrakt-sha256\"?\s*:\s*\"?([0-9a-f]{64})")


def les_yaml(navn: str):
    return yaml.safe_load((KONTRAKTER / navn).read_text(encoding="utf-8"))


def les_json(navn: str):
    return json.loads((KONTRAKTER / navn).read_text(encoding="utf-8"))


def sha256_fil(sti: Path) -> str:
    return hashlib.sha256(sti.read_bytes()).hexdigest()


def protokoller():
    spec = importlib.util.spec_from_file_location("kontrakt_protocols", KONTRAKTER / "protocols.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def implementert() -> set[str]:
    data = yaml.safe_load(IMPLEMENTERT_FIL.read_text(encoding="utf-8")) or {}
    return set(data.get("leveranser") or [])


def mangler(hva: str, leveranse: str):
    """Noe mangler. xfail før leveransen er meldt implementert, feil etterpå."""
    if leveranse in implementert():
        pytest.fail(f"{hva} mangler, men {leveranse} står som implementert i tests/porter/implementert.yaml")
    pytest.xfail(f"ikke implementert: {hva}")


def modul_eller_xfail(navn: str):
    if not (ROT / navn / "__init__.py").is_file():
        mangler(f"{navn}/__init__.py", navn)
    try:
        return importlib.import_module(navn)
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{navn}/ finnes, men kan ikke importeres: {e!r}")


def attr_eller_xfail(mod, attr: str):
    if not hasattr(mod, attr):
        mangler(f"{mod.__name__}.{attr}", mod.__name__.split(".")[0])
    return getattr(mod, attr)


def fil_eller_xfail(rel: str) -> Path:
    sti = ROT / rel
    if not sti.exists():
        mangler(rel, rel)
    return sti


def sjekk_stempel(generert: Path, kilde: Path):
    """Generert fil skal bære sha256 av kilden den er generert fra."""
    treff = STEMPEL.search(generert.read_text(encoding="utf-8"))
    assert treff, f"{generert.relative_to(ROT)} mangler stempellinje 'kontrakt-sha256: <hash>'"
    assert treff.group(1) == sha256_fil(kilde), (
        f"{generert.relative_to(ROT)} er generert fra en annen versjon av "
        f"{kilde.relative_to(ROT)}. Generer på nytt; ikke rett stempelet."
    )


def opptak_jsonl(mappe: str) -> list[tuple[Path, list[dict]]]:
    """Innspilte samtaler/kall: én JSON per linje. Tomme filer er feil."""
    filer = sorted((ROT / mappe).glob("*.jsonl")) if (ROT / mappe).is_dir() else []
    if not filer:
        mangler(f"opptak i {mappe}/*.jsonl", mappe)
    ut = []
    for f in filer:
        linjer = [json.loads(linje) for linje in f.read_text(encoding="utf-8").splitlines() if linje.strip()]
        assert linjer, f"{f.relative_to(ROT)} er tom"
        ut.append((f, linjer))
    return ut


def fabrikk_eller_xfail(navn: str):
    """Henter en fabrikk fra protocols.FABRIKKER og sjekker parameternavnene."""
    modulnavn, funksjon = navn.split(".")
    f = attr_eller_xfail(modul_eller_xfail(modulnavn), funksjon)
    forventet = protokoller().FABRIKKER[navn]
    assert parameternavn(f) == forventet, f"{navn}: parameterne skal være {forventet}"
    return f


def typer():
    """De genererte Python-typene (schema/python/kontrakt.py). xfail til de finnes."""
    fil_eller_xfail("schema/python/kontrakt.py")
    try:
        return importlib.import_module("schema.python.kontrakt")
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"schema/python/kontrakt.py kan ikke importeres: {e!r}")


def felt(obj, navn: str):
    """Les et felt fra dict eller objekt, og pakk ut enum-verdier."""
    v = obj[navn] if isinstance(obj, dict) else getattr(obj, navn)
    return getattr(v, "value", v)


def parameternavn(funksjon) -> list[str]:
    return [p.name for p in inspect.signature(funksjon).parameters.values() if p.name != "self"]


def protokoll_metoder(protokoll) -> list[str]:
    return [n for n, v in vars(protokoll).items() if callable(v) and not n.startswith("_")]


def openapi_validator(spec: dict, komponent: str):
    """jsonschema-validator for components/schemas/<komponent> i et OpenAPI 3.1-dokument."""
    from jsonschema import Draft202012Validator
    from referencing import Registry
    from referencing.jsonschema import DRAFT202012

    uri = "urn:kontrakt:openapi"
    reg = Registry().with_resource(uri, DRAFT202012.create_resource(spec))
    return Draft202012Validator({"$ref": f"{uri}#/components/schemas/{komponent}"}, registry=reg)
