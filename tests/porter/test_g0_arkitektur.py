"""G0: hele kartet. Kart, fasit og kode skal være enige om hvem som kaller hvem."""
import ast
import json
import re
from pathlib import Path

import pytest
import yaml

from _laas import ROT

MODULER = yaml.safe_load((ROT / "docs" / "moduler.yaml").read_text(encoding="utf-8"))
MOD = MODULER["moduler"]
KODE = {n for n, m in MOD.items() if m.get("type") == "kode"}
PY_MODULER = {n for n in KODE if MOD[n].get("sprak") == "py"}
TS_MODULER = {n for n in KODE if MOD[n].get("sprak") == "ts"}
TS_FILER = ("*.ts", "*.tsx", "*.mts", "*.cts", "*.js", "*.jsx", "*.mjs", "*.cjs")
TS_IMPORT = re.compile(
    r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*|\bexport\s*\*\s*from\s*)["']([^"']+)["']""")


def _kartets_avhengigheter():
    html = (ROT / "docs" / "modulkart.html").read_text(encoding="utf-8")
    blokk = re.search(r"const deps = (\{.*?\});", html, re.S)
    assert blokk, "Fant ikke `const deps = {...}` i docs/modulkart.html"
    js = blokk.group(1)
    js = re.sub(r"([{,]\s*)([A-Za-z_]\w*)\s*:", r'\1"\2":', js)  # nøkler → JSON
    js = re.sub(r",\s*([}\]])", r"\1", js)                       # avsluttende komma
    return json.loads(js)


def test_alle_avhengigheter_peker_paa_kjente_moduler():
    for navn, m in MOD.items():
        for mal in m.get("kan_kalle", []):
            assert mal in MOD, f"{navn} kan_kalle ukjent modul {mal!r}"
            assert mal != navn


def test_modulkartet_er_i_takt_med_fasiten():
    kart = _kartets_avhengigheter()
    assert set(kart) == set(MOD), (
        f"Moduler bare i kartet: {sorted(set(kart) - set(MOD))}, "
        f"bare i moduler.yaml: {sorted(set(MOD) - set(kart))}"
    )
    for navn, m in MOD.items():
        assert set(kart[navn]) == set(m.get("kan_kalle", [])), (
            f"{navn}: kartet sier {sorted(kart[navn])}, moduler.yaml sier {sorted(m.get('kan_kalle', []))}"
        )


def test_kodemoduler_har_mappe():
    for navn, m in MOD.items():
        if m.get("type") == "kode":
            assert (ROT / navn).is_dir(), f"Kodemodulen {navn}/ mangler som mappe"


def _python_importer(fil: Path):
    tre = ast.parse(fil.read_text(encoding="utf-8"), filename=str(fil))
    for node in ast.walk(tre):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0], node.lineno
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".")[0], node.lineno


@pytest.mark.parametrize("modul", sorted(PY_MODULER))
def test_python_importerer_bare_tillatte_moduler(modul):
    tillatt = set(MOD[modul].get("kan_kalle", [])) | {modul}
    brudd = []
    for fil in sorted((ROT / modul).rglob("*.py")):
        for importert, linje in _python_importer(fil):
            if importert in PY_MODULER and importert not in tillatt:
                brudd.append(f"{fil.relative_to(ROT)}:{linje} importerer {importert}")
    assert not brudd, f"{modul}/ har ulovlige avhengigheter:\n" + "\n".join(brudd)


def _ts_maal(fil: Path, spesifikator: str):
    """Hvilken modul i repoet en import peker på, eller None for npm-pakker."""
    if spesifikator.startswith("@juss/"):
        return spesifikator.split("/")[1]
    if not spesifikator.startswith("."):
        return None
    maal = (fil.parent / spesifikator).resolve()
    try:
        return maal.relative_to(ROT).parts[0]
    except ValueError:
        return "<utenfor repoet>"


@pytest.mark.parametrize("modul", sorted(TS_MODULER))
def test_typescript_importerer_bare_tillatte_moduler(modul):
    tillatt = set(MOD[modul].get("kan_kalle", [])) | {modul}
    brudd = []
    for moenster in TS_FILER:
        for fil in sorted((ROT / modul).rglob(moenster)):
            if "node_modules" in fil.parts or ".next" in fil.parts:
                continue
            for nr, linje in enumerate(fil.read_text(encoding="utf-8").splitlines(), 1):
                for spes in TS_IMPORT.findall(linje):
                    maal = _ts_maal(fil, spes)
                    if maal is not None and maal not in tillatt:
                        brudd.append(f"{fil.relative_to(ROT)}:{nr} importerer {spes} ({maal})")
    assert not brudd, f"{modul}/ har ulovlige avhengigheter:\n" + "\n".join(brudd)


def test_aktive_porter_har_test():
    for port in MODULER["porter"]:
        if port["status"] == "aktiv":
            assert (ROT / "tests" / "porter" / port["test"]).is_file(), (
                f"Port {port['id']} er aktiv, men {port['test']} finnes ikke"
            )
