"""Hele GjennomgangWorkflow med testfakene til domenemodulene i Temporal sitt testmiljø.

Sjekker rutingsreglene 1–5 (docs/kontrakter.md §3), fullstendighet, budsjettvakten, idempotens og
at funn og Kjoring havner i lagret.
"""
from __future__ import annotations

import concurrent.futures
from pathlib import Path

import pytest
from temporalio.testing import ActivityEnvironment, WorkflowEnvironment
from temporalio.worker import Worker
from ulid import ULID

from decision import FalskBeslutningsklient, last_begreper
from llm import FalskLLM
from output import FalskOutputWriter
from parse import FalskDocumentParser
from playbook import les_playbook
from review import AKTIVITETER, Avhengigheter, GjennomgangInput, GjennomgangWorkflow, Steg, sett_avhengigheter
from review.lager import MinneLager
from schema.python.kontrakt import Beslutning, Kandidat, Kjoring, Ledd, Regelbrudd
from verify import FalskVerifier

KOE = "test-gjennomgang"

KONTRAKT = """Kontrakt om oppføring av bolig
# 1 Dagmulkt
1.1 Ved forsinkelse betaler entreprenøren dagmulkt på 0,5 promille av vederlaget per dag.
# 2 Betaling
2.1 Vederlaget betales i tre avdrag etter betalingsplanen i vedlegg 1 til denne kontrakten.
# 3 Endringer
3.1 Entreprenøren kan nekte endringer som øker vederlaget med mer enn fem prosent av totalen.
# 4 Avbestilling
4.1 Forbrukeren kan avbestille mot et gebyr som fastsettes av entreprenøren etter eget skjønn.
# 5 Frister
5.1 Arbeidet skal være ferdig innen 1. juni 2027, med mindre partene avtaler noe annet skriftlig.
"""

LEDD = Ledd(id="LOV-1997-06-13-43/§18/2", lov_id="LOV-1997-06-13-43", lov_kort="buofl", paragraf="18", ledd_nr=2,
            tekst="Dagmulkta skal vere minst 1 promille av det avtalte vederlaget per dag.",
            url="https://lovdata.no/lov/1997-06-13-43/§18")

BEGREP = {"1.1": "kj:Dagmulkt", "2.1": "kj:Betaling", "3.1": "kj:Endring", "4.1": "kj:Avbestilling",
          "5.1": "kj:Frist"}
# vurder per klausul: (valgt, utfall)
VURDER = {"2.1": ("SAMSVAR", "godta"), "3.1": ("AVVIK_PLAYBOOK", "godta"), "4.1": ("AVVIK_PLAYBOOK", "eskaler"),
          "5.1": ("SAMSVAR", "godta")}


def _b(type_, valgt, utfall="godta", sannsynligheter=None):
    return Beslutning(type=type_, valgt=valgt, konfidens=0.9, utfall=utfall, terskel=0.8, modell="falsk",
                      sannsynligheter=sannsynligheter)


class FalskRetriever:
    def finn_kandidater(self, klausul, begreper, maks=30):
        return [Kandidat(ledd=LEDD, kilder=["begrep"], score=1.0)]


class DyrLLM(FalskLLM):
    """FalskLLM der eskaler og skriv_funn koster 0,05 USD per kall (for budsjettvakten)."""

    @property
    def kostnad_usd(self) -> float:
        return 0.05 * sum(1 for m, _ in self.kall if m in ("eskaler", "skriv_funn"))


def lag_beslutning():
    def klassifiser(k):
        b = BEGREP.get(k.nummer)
        return _b("KLASSIFISER_BEGREP", [b] if b else [], "godta" if b else "avsta",
                  [{"alternativ": b, "sannsynlighet": 0.9}] if b else None)

    def vurder(k, ledd, regler):
        valgt, utfall = VURDER[k.nummer]
        return _b("VURDER_SAMSVAR", valgt, utfall)

    return FalskBeslutningsklient({
        "klassifiser": klassifiser,
        "velg_ledd": lambda k, kand: _b("VELG_LEDD", [LEDD.id]),
        "vurder": vurder,
        "stotter": lambda ledd, p: _b("STOTTER_PASTAND", True),
        # Kontrakten regulerer ikke garanti; alt annet påkrevd er dekket.
        "regulerer": lambda kontrakt, begrep: _b("REGULERER_BEGREP", begrep.id != "kj:Garanti", "godta",
                                                 [{"alternativ": "regulerer",
                                                   "sannsynlighet": 0.1 if begrep.id == "kj:Garanti" else 0.9}]),
    })


@pytest.fixture
def oppsett(tmp_path: Path):
    lager = MinneLager(ledd={LEDD.id: LEDD.model_dump(mode="json")})
    beslutninger: list[FalskBeslutningsklient] = []
    llmer: list[FalskLLM] = []
    regelbrudd = [Regelbrudd(regel_id="R-DM-01", begrep="kj:Dagmulkt", felt="sats_promille", verdi=0.5,
                             krav="minst 1 promille", ledd_id=LEDD.id),
                  Regelbrudd(regel_id="P-BE-01", begrep="kj:Betaling", felt="antall_avdrag", verdi=3,
                             krav="høyst 2 avdrag før overtakelse", ledd_id=None)]
    verifiserstatus = {"status": "verifisert"}

    def ny_beslutning():
        beslutninger.append(lag_beslutning())
        return beslutninger[-1]

    def ny_llm(klasse=FalskLLM):
        llmer.append(klasse())
        return llmer[-1]

    avh = Avhengigheter(
        parser=FalskDocumentParser(), retriever=FalskRetriever(), beslutning=ny_beslutning, llm=ny_llm,
        verifier=lambda beslutning, ledd: FalskVerifier(regelbrudd=regelbrudd, status=verifiserstatus["status"]),
        skriver=FalskOutputWriter(), lager=lager, begreper=last_begreper, playbook=les_playbook, budsjett_usd=0.5)
    sett_avhengigheter(avh)
    fil = tmp_path / "kontrakt.txt"
    fil.write_text(KONTRAKT, encoding="utf-8")
    return {"avh": avh, "lager": lager, "fil": fil, "beslutninger": beslutninger, "llmer": llmer, "ny_llm": ny_llm,
            "verifiserstatus": verifiserstatus}


async def _kjor(fil: Path, signaler: bool = True, schema_versjon: str = "1.0.0"):
    kid = str(ULID())
    async with await WorkflowEnvironment.start_time_skipping() as env:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            async with Worker(env.client, task_queue=KOE, workflows=[GjennomgangWorkflow],
                              activities=list(AKTIVITETER.values()), activity_executor=pool):
                h = await env.client.start_workflow(GjennomgangWorkflow.run, GjennomgangInput(kid, str(fil), schema_versjon),
                                                    id=kid, task_queue=KOE)
                if signaler:
                    # Vent til analysen er ferdig, og godkjenn alle uverifiserte funn.
                    while (s := await h.query(GjennomgangWorkflow.status))["status"] not in (
                            "venter_vurdering", "ferdig", "feilet"):
                        await env.sleep(1)
                    return kid, h, s, await h.result()
                return kid, h, None, await h.result()


def _funn(lager: MinneLager, kid: str) -> dict:
    return {f["klausul_id"].rsplit("/", 1)[-1] if f.get("klausul_id") else f"mangel:{f['begrep']}": f
            for f in lager.funn.values() if f["kjoring_id"] == kid}


def _kall(kliente, metode) -> list[str]:
    def nummer(x):
        return x[0].nummer if isinstance(x, list) else x.nummer
    return sorted(nummer(a[0]) for k in kliente for m, a in k.kall if m == metode)


@pytest.mark.asyncio
async def test_rutingsreglene(oppsett):
    kid, _h, _, slutt = await _kjor(oppsett["fil"], signaler=False)
    # Mangelen (garanti) er uverifisert, så kjøringen venter. Hent tilstanden før vi godkjenner.
    funn = _funn(oppsett["lager"], kid)

    # Regel 1: lovbrudd fra sjekk_regler → STRIDER_MOT_LOV avgjort av regel, uten vurder.
    assert funn["1.1"]["vurdering"] == "STRIDER_MOT_LOV" and funn["1.1"]["avgjort_av"] == "regel"
    assert funn["1.1"]["type"] == "strid" and funn["1.1"]["regelbrudd"][0]["regel_id"] == "R-DM-01"
    assert "1.1" not in _kall(oppsett["beslutninger"], "vurder")
    # Regel 2 og 4: SAMSVAR (godta) gir ikke funn; AVVIK_PLAYBOOK (godta) avgjøres av Jev.
    assert "5.1" not in funn
    # Playbookbrudd (P-…) når Jev sier SAMSVAR → AVVIK_PLAYBOOK avgjort av regel.
    assert funn["2.1"]["vurdering"] == "AVVIK_PLAYBOOK" and funn["2.1"]["avgjort_av"] == "regel"
    assert funn["2.1"]["regelbrudd"][0]["regel_id"] == "P-BE-01"
    assert funn["3.1"]["vurdering"] == "AVVIK_PLAYBOOK" and funn["3.1"]["avgjort_av"] == "jev"
    # Regel 3: eskaler → LLM, avgjort av opus.
    assert funn["4.1"]["vurdering"] == "KAN_IKKE_AVGJORES" and funn["4.1"]["avgjort_av"] == "opus"
    assert _kall(oppsett["llmer"], "eskaler") == ["4.1"]
    # Alle funn går gjennom skriv_funn og får verifiserte sitater (FalskVerifier sier verifisert).
    assert _kall(oppsett["llmer"], "skriv_funn") == ["1.1", "2.1", "3.1", "4.1"]
    for n in ("1.1", "2.1", "3.1", "4.1"):
        assert funn[n]["status"] == "verifisert" and funn[n]["sitater"][0]["ledd_id"] == LEDD.id
    # kj:Frist har ingen Fakta-klasse: hent_fakta prøves, sjekk_regler hoppes over.
    assert ("sjekk_regler", f"{kid}/5.1#kj:Frist") not in {(s, n) for (_, s, n) in oppsett["lager"].steg}
    # Fullstendighet: garanti mangler → funn med klausul_id null, uverifisert (regel 5: venter_vurdering).
    mangel = funn["mangel:kj:Garanti"]
    assert mangel["type"] == "mangel" and mangel.get("klausul_id") is None and mangel["status"] == "uverifisert"
    assert set(funn) == {"1.1", "2.1", "3.1", "4.1", "mangel:kj:Garanti"}

    # Ingen signal kom: workflowen gir opp etter 30 dager og står fortsatt i venter_vurdering.
    assert slutt["status"] == "venter_vurdering"
    Kjoring.model_validate(slutt)


@pytest.mark.asyncio
async def test_uverifisert_sitat_gir_uverifisert_funn(oppsett):
    # Regel 5: et funn med et uverifisert sitat blir uverifisert.
    oppsett["verifiserstatus"]["status"] = "uverifisert"
    kid, _h, _, slutt = await _kjor(oppsett["fil"], signaler=False)
    funn = _funn(oppsett["lager"], kid)
    assert {k: f["status"] for k, f in funn.items() if not k.startswith("mangel")} == {
        "1.1": "uverifisert", "2.1": "uverifisert", "3.1": "uverifisert", "4.1": "uverifisert"}
    assert slutt["status"] == "venter_vurdering"


@pytest.mark.asyncio
async def test_venter_vurdering_til_signal(oppsett):
    kid = str(ULID())
    async with await WorkflowEnvironment.start_time_skipping() as env:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            async with Worker(env.client, task_queue=KOE, workflows=[GjennomgangWorkflow],
                              activities=list(AKTIVITETER.values()), activity_executor=pool):
                h = await env.client.start_workflow(GjennomgangWorkflow.run,
                                                    GjennomgangInput(kid, str(oppsett["fil"]), "1.0.0"),
                                                    id=kid, task_queue=KOE)
                while (s := await h.query(GjennomgangWorkflow.status))["status"] != "venter_vurdering":
                    assert s["status"] not in ("ferdig", "feilet"), s
                    await env.sleep(1)
                assert s["fremdrift"] == {"klausuler": 11, "ferdige": 11}  # 0, 1, 1.1 … 5, 5.1
                assert oppsett["lager"].kjoringer[kid]["docx_ref"].endswith("-kommentert.docx")
                mangel = [f for f in oppsett["lager"].funn.values() if f["kjoring_id"] == kid and f["type"] == "mangel"]
                await h.signal(GjennomgangWorkflow.advokat_vurdering, args=[mangel[0]["id"], "godkjent", "ok"])
                slutt = await h.result()
    assert slutt["status"] == "ferdig" and slutt["ferdig"]
    Kjoring.model_validate(slutt)
    Kjoring.model_validate(s)
    assert slutt["kontrakt_id"] == kid
    assert oppsett["lager"].kjoringer[kid]["status"] == "ferdig"
    assert oppsett["lager"].funn[mangel[0]["id"]]["status"] == "godkjent"


@pytest.mark.asyncio
async def test_budsjettvakt(oppsett):
    # eskaler og skriv_funn koster 0,05 USD; budsjettet på 0,15 tåler ikke alle fem kallene.
    # Vakten reserverer 0,03 per kall som pågår, så overskridelsen er høyst 4 parallelle × (0,05 − 0,03).
    oppsett["avh"].llm = lambda: oppsett["ny_llm"](DyrLLM)
    oppsett["avh"].budsjett_usd = 0.15
    kid, _h, _, slutt = await _kjor(oppsett["fil"], signaler=False)
    funn = _funn(oppsett["lager"], kid)
    assert slutt["kostnad_usd"] <= 0.15 + 4 * 0.02 + 1e-9
    assert "Budsjettet" in (slutt["feil"] or "")
    uverif = [f for k, f in funn.items() if not k.startswith("mangel") and f["status"] == "uverifisert"]
    assert uverif, "minst ett funn skal ha blitt stoppet av budsjettet"
    for f in uverif:
        assert f["begrunnelse"].startswith("Ikke ferdig vurdert") and not f["sitater"]


@pytest.mark.asyncio
async def test_ukjent_schemaversjon_gir_feilet(oppsett):
    kid, _h, _, slutt = await _kjor(oppsett["fil"], signaler=False, schema_versjon="2.0.0")
    assert slutt["status"] == "feilet" and "schema_versjon" in slutt["feil"]
    Kjoring.model_validate(slutt)
    assert oppsett["lager"].kjoringer[kid]["status"] == "feilet"


def test_aktivitetene_er_idempotente(oppsett):
    env = ActivityEnvironment()
    kid = str(ULID())
    tilstand = {"id": kid, "status": "parser", "fremdrift": {"klausuler": 0, "ferdige": 0}}
    p1 = env.run(AKTIVITETER["parse_kontrakt"], Steg(kid, tilstand=tilstand,
                                                     data={"fil_ref": str(oppsett["fil"]), "schema_versjon": "1.0.0"}))
    p2 = env.run(AKTIVITETER["parse_kontrakt"], Steg(kid, tilstand=tilstand,
                                                     data={"fil_ref": str(oppsett["fil"]), "schema_versjon": "1.0.0"}))
    assert p1 == p2  # samme kontrakt_id: andre kall leser steg_resultat
    kl = f"{p1['kontrakt_id']}/1.1"
    assert (kid, "parse_kontrakt", "kjoring") in oppsett["lager"].steg
    env.run(AKTIVITETER["klassifiser"], Steg(kid, kl, tilstand=tilstand))
    env.run(AKTIVITETER["klassifiser"], Steg(kid, kl, tilstand=tilstand))
    assert len(oppsett["beslutninger"]) == 1
    assert oppsett["lager"].kjoringer[kid]["status"] == "parser"


@pytest.mark.asyncio
async def test_avvist_funn_er_ikke_med_i_word_fila(oppsett):
    import docx

    kid = str(ULID())
    fil = Path(oppsett["fil"])
    ut = fil.with_name(f"{fil.stem}-kommentert.docx")
    async with await WorkflowEnvironment.start_time_skipping() as env:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            async with Worker(env.client, task_queue=KOE, workflows=[GjennomgangWorkflow],
                              activities=list(AKTIVITETER.values()), activity_executor=pool):
                h = await env.client.start_workflow(GjennomgangWorkflow.run,
                                                    GjennomgangInput(kid, str(fil), "1.0.0"),
                                                    id=kid, task_queue=KOE)
                while (await h.query(GjennomgangWorkflow.status))["status"] != "venter_vurdering":
                    await env.sleep(1)
                mangel = [f for f in oppsett["lager"].funn.values() if f["kjoring_id"] == kid and f["type"] == "mangel"]
                for_ = [p.text for p in docx.Document(str(ut)).paragraphs]
                assert any(p.startswith("mangel:") for p in for_)
                await h.signal(GjennomgangWorkflow.advokat_vurdering, args=[mangel[0]["id"], "avvist", None])
                await h.result()
    etter = [p.text for p in docx.Document(str(ut)).paragraphs]
    assert not any(p.startswith("mangel:") for p in etter)
