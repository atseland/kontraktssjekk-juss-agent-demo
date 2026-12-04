"""G3 assistant → api. Typer D og E.

Krav til implementasjonen:
  - assistant/verktoy.json er generert fra contracts/assistent.yaml (stempel) og har
    {"pi": {"noTools": true}, "verktoy": [{"navn", "operasjon", "endrer"}, …]} likt kontrakten.
  - assistant/package.json har skriptet "vis-oppsett". Det bygger pi-sesjonen med samme kode
    som tjenesten bruker, men med en testdobbel for modellen, og skriver til stdout:
        {"noTools": true, "verktoy": ["<navn>", …]}
    der verktoy er verktøyene som faktisk er registrert i sesjonen.
"""
import json
import shutil
import subprocess

from _hjelp import KONTRAKTER, ROT, fil_eller_xfail, les_yaml, mangler, sjekk_stempel

KONTRAKT = les_yaml("assistent.yaml")


def _verktoy():
    return fil_eller_xfail("assistant/verktoy.json")


def test_verktoy_er_generert_fra_kontrakten():
    sjekk_stempel(_verktoy(), KONTRAKTER / "assistent.yaml")


def test_verktoy_er_like_kontrakten():
    faktisk = json.loads(_verktoy().read_text(encoding="utf-8"))
    norm = lambda vs: sorted((v["navn"], v["operasjon"], v["endrer"]) for v in vs)  # noqa: E731
    assert norm(faktisk["verktoy"]) == norm(KONTRAKT["verktoy"])
    assert faktisk["pi"]["noTools"] is True


def test_sesjonen_registrerer_bare_kontraktens_verktoy():
    pakke = fil_eller_xfail("assistant/package.json")
    if "vis-oppsett" not in json.loads(pakke.read_text(encoding="utf-8")).get("scripts", {}):
        mangler("npm-skriptet vis-oppsett i assistant/package.json", "assistant")
    npm = shutil.which("npm")
    assert npm, "npm mangler på maskinen"
    res = subprocess.run([npm, "--prefix", str(ROT / "assistant"), "run", "--silent", "vis-oppsett"],
                         capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, res.stderr[-2000:]
    oppsett = json.loads(res.stdout)
    assert oppsett["noTools"] is True, "pi sine innebygde verktøy er på"
    assert sorted(oppsett["verktoy"]) == sorted(v["navn"] for v in KONTRAKT["verktoy"])
