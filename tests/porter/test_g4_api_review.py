"""G4 api → review (Temporal). Typer B og E.

Krav til implementasjonen (review/__init__.py):
  - GjennomgangWorkflow: @workflow.defn med query `status` og signal `advokat_vurdering`.
  - AKTIVITETER: {navn: aktivitetsfunksjon} med nøyaktig navnene i contracts/temporal.yaml.
  - AKTIVITETSVALG: {navn: {"tidsavbrudd_s": int, "forsok": int, "nokkel": str}} likt kontrakten.
  - idempotensnokkel(steg: str, klausul_id: str | None, begrep: str | None) -> str
    gir nøklene i temporal.yaml idempotens.eksempler.
  - review/historikk/*.json: eksporterte workflow-historikker. Replay skal gå uten
    ikke-determinisme-feil, så endringer i workflowen ikke knekker kjøringer som pågår.
"""
import pytest

from _hjelp import ROT, attr_eller_xfail, les_yaml, mangler, modul_eller_xfail, parameternavn

KONTRAKT = les_yaml("temporal.yaml")


def _review():
    return modul_eller_xfail("review")


def test_aktivitetene_er_som_i_kontrakten():
    akt = attr_eller_xfail(_review(), "AKTIVITETER")
    assert set(akt) == {a["navn"] for a in KONTRAKT["aktiviteter"]}


def test_aktivitetsvalg_er_som_i_kontrakten():
    valg = attr_eller_xfail(_review(), "AKTIVITETSVALG")
    forventet = {a["navn"]: {"tidsavbrudd_s": a["tidsavbrudd_s"], "forsok": a["forsok"], "nokkel": a["nokkel"]}
                 for a in KONTRAKT["aktiviteter"]}
    assert valg == forventet


@pytest.mark.parametrize("eks", KONTRAKT["idempotens"]["eksempler"], ids=lambda e: e["nokkel"])
def test_idempotensnokkel(eks):
    lag = attr_eller_xfail(_review(), "idempotensnokkel")
    assert parameternavn(lag) == ["steg", "klausul_id", "begrep"]
    assert lag(eks["steg"], eks["klausul_id"], eks["begrep"]) == eks["nokkel"]


def test_workflow_har_query_og_signal():
    wf = attr_eller_xfail(_review(), KONTRAKT["workflow"]["navn"])
    from temporalio.workflow import _Definition

    defn = _Definition.from_class(wf)
    assert defn is not None, "workflowen mangler @workflow.defn"
    for q in KONTRAKT["workflow"]["queries"]:
        assert q in defn.queries, f"mangler query {q}"
    for s in KONTRAKT["workflow"]["signals"]:
        assert s in defn.signals, f"mangler signal {s}"


def test_historikk_spilles_av_uten_feil():
    wf = attr_eller_xfail(_review(), KONTRAKT["workflow"]["navn"])
    filer = sorted((ROT / "review" / "historikk").glob("*.json"))
    if not filer:
        mangler("review/historikk/*.json", "review/historikk")
    import asyncio

    from temporalio.client import WorkflowHistory
    from temporalio.worker import Replayer

    async def spill():
        replayer = Replayer(workflows=[wf])
        for f in filer:
            await replayer.replay_workflow(WorkflowHistory.from_json(f.stem, f.read_text(encoding="utf-8")))

    asyncio.run(spill())
