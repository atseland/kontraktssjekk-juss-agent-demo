"""Endepunktene i api/ mot testdatabasen, med falsk Temporal, falskt søk og falsk Jev.

Alle svar valideres mot komponentskjemaene i contracts/api.openapi.yaml.
"""
from __future__ import annotations

import pytest
from api_hjelp import (
    FUNN_1,
    FUNN_2,
    KJORING_FERDIG,
    KJORING_PAAGAAR,
    KONTRAKT_ID,
    LEDD_12_1,
    LEDD_18_1,
    LEDD_18_2,
    LEDD_18_3,
    valider,
    valider_problem,
)
from psycopg.types.json import Jsonb

from api.arbeidsflyt import ArbeidsflytIkkeFunnet, ArbeidsflytUtilgjengelig
from api.sok import RetrievalSok
from schema.python.kontrakt import Beslutning
from verify import lag_verifier

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

from pathlib import Path as _Path

import yaml as _yaml

# Versjonen står i kontrakten (docs/kontrakter.md §9), ikke i testen.
_KONTRAKTSVERSJON = _yaml.safe_load((_Path(__file__).resolve().parents[2] / "contracts" / "schema.linkml.yaml")
                                   .read_text(encoding="utf-8"))["version"]


# --- Versjon og feilformat ----------------------------------------------------------------------

def test_schema_versjon_i_alle_svar(klient):
    svar = klient.get(f"/kjoringer/{KJORING_FERDIG}")
    assert svar.headers["schema-versjon"] == _KONTRAKTSVERSJON
    valider_problem(klient.get("/kjoringer/finnes-ikke"), 404)


def test_ukjent_hovedversjon_gir_400(klient):
    valider_problem(klient.get(f"/kjoringer/{KJORING_FERDIG}", headers={"Schema-Versjon": "2.0.0"}), 400)
    assert klient.get(f"/kjoringer/{KJORING_FERDIG}", headers={"Schema-Versjon": "1.4.0"}).status_code == 200


def test_valideringsfeil_er_problem_json(klient):
    valider_problem(klient.patch(f"/funn/{FUNN_1}", json={"status": "kanskje"}), 422)


def test_openapi_dokumenterer_feil_som_problem_json(klient):
    spec = klient.get("/openapi.json").json()
    for ops in spec["paths"].values():
        for op in ops.values():
            assert "422" not in op["responses"]
            assert "application/problem+json" in op["responses"]["default"]["content"]


# --- POST /kontrakter ---------------------------------------------------------------------------

def test_start_gjennomgang(klient, arbeidsflyt, sql, tmp_path):
    svar = klient.post("/kontrakter", files={"fil": ("../k01.docx", b"PK innhold", DOCX)})
    assert svar.status_code == 202, svar.text
    valider("KjoringStartet", svar.json())
    kid = svar.json()["kjoring_id"]

    lagret = tmp_path / "filer" / kid / "k01.docx"
    assert lagret.read_bytes() == b"PK innhold"
    assert arbeidsflyt.startet == [{"kjoring_id": kid, "fil_ref": str(lagret.resolve()), "schema_versjon": _KONTRAKTSVERSJON}]
    assert sql("SELECT status, kontrakt_id FROM kjoring WHERE id = %s", kid) == [{"status": "mottatt",
                                                                                 "kontrakt_id": None}]
    kjoring = klient.get(f"/kjoringer/{kid}").json()
    valider("Kjoring", kjoring)
    assert kjoring["status"] == "mottatt"


def test_start_avviser_ukjent_filtype(klient, arbeidsflyt):
    valider_problem(klient.post("/kontrakter", files={"fil": ("k.txt", b"x", "text/plain")}), 415)
    assert arbeidsflyt.startet == []


def test_start_som_feiler_merker_kjoringen_feilet(lag_klient, arbeidsflyt, sql):
    arbeidsflyt.feil_ved_start = ArbeidsflytUtilgjengelig("nede")
    klient = lag_klient()
    valider_problem(klient.post("/kontrakter", files={"fil": ("k.pdf", b"%PDF", "application/pdf")}), 503)
    rader = sql("SELECT status, feil FROM kjoring WHERE id NOT IN (%s, %s)", KJORING_FERDIG, KJORING_PAAGAAR)
    assert len(rader) == 1 and rader[0]["status"] == "feilet" and "nede" in rader[0]["feil"]


# --- GET /kjoringer/{id} ------------------------------------------------------------------------

def test_kjoring_ferdig_fra_postgres(klient):
    svar = klient.get(f"/kjoringer/{KJORING_FERDIG}")
    assert svar.status_code == 200
    data = svar.json()
    valider("Kjoring", data)
    assert data["kontrakt_id"] == KONTRAKT_ID
    assert data["fremdrift"] == {"klausuler": 2, "ferdige": 2}
    assert data["kostnad_usd"] == pytest.approx(0.1234)


def test_kjoring_fremdrift_fra_workflow_query(klient, arbeidsflyt):
    arbeidsflyt.statussvar = {"status": "analyserer", "fremdrift": {"klausuler": 12, "ferdige": 5}}
    data = klient.get(f"/kjoringer/{KJORING_PAAGAAR}").json()
    valider("Kjoring", data)
    assert data["fremdrift"] == {"klausuler": 12, "ferdige": 5}
    assert data["status"] == "parser"           # Postgres er fasit for status
    assert data["kontrakt_id"] == KJORING_PAAGAAR   # ikke parset ennå: kontrakten får kjøringens ID


def test_kjoring_uten_query_svar(klient):
    data = klient.get(f"/kjoringer/{KJORING_PAAGAAR}").json()
    assert data["fremdrift"] == {"klausuler": 0, "ferdige": 0}


# --- GET /kjoringer ------------------------------------------------------------------------------

def test_list_kjoringer_nyeste_forst(klient):
    svar = klient.get("/kjoringer")
    assert svar.status_code == 200
    data = svar.json()
    for k in data:
        valider("Kjoring", k)
    # Begge radene lages i samme transaksjon (lik startet), så id avgjør: synkende.
    assert [k["id"] for k in data] == sorted([KJORING_FERDIG, KJORING_PAAGAAR], reverse=True)
    assert {k["id"]: k["kontrakt_id"] for k in data}[KJORING_PAAGAAR] == KJORING_PAAGAAR


def test_list_kjoringer_grense(klient):
    assert len(klient.get("/kjoringer?grense=1").json()) == 1
    valider_problem(klient.get("/kjoringer?grense=0"), 422)
    valider_problem(klient.get("/kjoringer?grense=101"), 422)


# --- GET /kjoringer/{id}/funn -------------------------------------------------------------------

def test_list_funn(klient):
    svar = klient.get(f"/kjoringer/{KJORING_FERDIG}/funn")
    assert svar.status_code == 200
    funn = svar.json()
    valider("Funn", funn, liste=True)
    assert [f["alvorlighet"] for f in funn] == ["hoy", "middels", "lav"]
    assert funn[0]["sitater"] == [{"ledd_id": LEDD_18_2, "tekst": "1 promille av det samla vederlaget"}]
    assert "klausul_id" not in funn[1]          # mangel: null utelates


@pytest.mark.parametrize("sporring,forventet", [
    ("status=uverifisert", [FUNN_2]),
    ("alvorlighet=hoy", [FUNN_1]),
    ("status=verifisert&alvorlighet=hoy,middels", [FUNN_1]),
])
def test_list_funn_filtre(klient, sporring, forventet):
    assert [f["id"] for f in klient.get(f"/kjoringer/{KJORING_FERDIG}/funn?{sporring}").json()] == forventet


def test_list_funn_ukjent_kjoring(klient):
    valider_problem(klient.get("/kjoringer/finnes-ikke/funn"), 404)


# --- GET /kjoringer/{id}/kontrakt ---------------------------------------------------------------

def test_hent_kontrakt(klient):
    data = klient.get(f"/kjoringer/{KJORING_FERDIG}/kontrakt").json()
    valider("Kontrakt", data)
    assert [k["nummer"] for k in data["klausuler"]] == ["4.1", "4.2"]
    assert data["klausuler"][0]["anker"] == {"fra_avsnitt": 10, "til_avsnitt": 11}


def test_hent_kontrakt_for_parse_gir_409(klient):
    valider_problem(klient.get(f"/kjoringer/{KJORING_PAAGAAR}/kontrakt"), 409)


# --- PATCH /funn/{id} ---------------------------------------------------------------------------

def test_vurder_funn_oppdaterer_og_sender_signal(klient, arbeidsflyt, sql):
    svar = klient.patch(f"/funn/{FUNN_2}", json={"status": "godkjent", "kommentar": "Ok."})
    assert svar.status_code == 200, svar.text
    valider("Funn", svar.json())
    assert svar.json()["status"] == "godkjent"
    assert sql("SELECT status FROM funn WHERE id = %s", FUNN_2) == [{"status": "godkjent"}]
    assert arbeidsflyt.signaler == [{"kjoring_id": KJORING_FERDIG, "funn_id": FUNN_2, "status": "godkjent",
                                     "kommentar": "Ok."}]


def test_vurder_funn_naar_workflowen_er_avsluttet(lag_klient, arbeidsflyt, sql):
    arbeidsflyt.feil_ved_signal = ArbeidsflytIkkeFunnet("borte")
    svar = lag_klient().patch(f"/funn/{FUNN_2}", json={"status": "avvist"})
    assert svar.status_code == 200
    assert sql("SELECT status FROM funn WHERE id = %s", FUNN_2) == [{"status": "avvist"}]


def test_vurder_funn_ruller_tilbake_naar_temporal_er_nede(lag_klient, arbeidsflyt, sql):
    arbeidsflyt.feil_ved_signal = ArbeidsflytUtilgjengelig("nede")
    valider_problem(lag_klient().patch(f"/funn/{FUNN_2}", json={"status": "avvist"}), 503)
    assert sql("SELECT status FROM funn WHERE id = %s", FUNN_2) == [{"status": "uverifisert"}]


def test_vurder_ukjent_funn(klient):
    valider_problem(klient.patch("/funn/finnes-ikke", json={"status": "avvist"}), 404)


# --- GET /kjoringer/{id}/docx -------------------------------------------------------------------

def test_docx_ferdig(klient):
    svar = klient.get(f"/kjoringer/{KJORING_FERDIG}/docx")
    assert svar.status_code == 200
    assert svar.headers["content-type"] == DOCX
    assert svar.content.startswith(b"PK")


def test_docx_ikke_ferdig_gir_409(klient):
    valider_problem(klient.get(f"/kjoringer/{KJORING_PAAGAAR}/docx"), 409)


# --- GET /ledd ----------------------------------------------------------------------------------

def test_hent_ledd_med_naboer_og_henvisninger(klient):
    svar = klient.get("/ledd", params={"ledd_id": LEDD_18_2})
    assert svar.status_code == 200
    data = svar.json()
    valider("Ledd", data)
    assert data["lov_kort"] == "buofl" and data["begreper"] == ["kj:Dagmulkt"]
    assert [n["id"] for n in data["nabo_ledd"]] == [LEDD_18_1, LEDD_18_3]
    assert data["henvisninger"] == [{"fra": LEDD_18_1, "til": LEDD_18_2, "til_type": "ledd", "type": "henvisning",
                                     "kilde": "regex", "sikkerhet": pytest.approx(0.85), "retning": "inn"}]


def test_hent_ledd_henvisning_til_paragraf(klient):
    data = klient.get("/ledd", params={"ledd_id": LEDD_12_1}).json()
    assert [(h["fra"], h["retning"]) for h in data["henvisninger"]] == [(LEDD_18_3, "inn")]
    data = klient.get("/ledd", params={"ledd_id": LEDD_18_3}).json()
    assert [(h["til"], h["retning"]) for h in data["henvisninger"]] == [("LOV-1997-06-13-43/§12", "ut")]


def test_hent_ledd_ukjent_og_ugyldig(klient):
    valider_problem(klient.get("/ledd", params={"ledd_id": "LOV-1997-06-13-43/§99/1"}), 404)
    valider_problem(klient.get("/ledd", params={"ledd_id": "tull"}), 422)


# --- GET /eval/siste ----------------------------------------------------------------------------

def test_eval_tom_gir_404(klient):
    valider_problem(klient.get("/eval/siste"), 404)


def test_eval_siste(klient, sql):
    felles = {"kontrakter": 8, "plantede_feil": 28, "funnet": 20, "falske_alarmer": 2,
              "feil_henvisninger_per_100": 1.5, "eskaleringsandel": 0.1, "kostnad_per_kontrakt_usd": 0.2,
              "tid_per_kontrakt_s": 50}
    sql("INSERT INTO eval_rapport VALUES ('a', '2026-01-01T00:00:00Z', %s)", Jsonb({**felles, "funnet": 1}))
    sql("INSERT INTO eval_rapport VALUES ('b', '2026-02-01T00:00:00Z', %s)",
        Jsonb({**felles, "per_steg": {"velg_ledd": {"presisjon": 0.9, "dekning": 0.8}}}))
    data = klient.get("/eval/siste").json()
    valider("EvalRapport", data)
    assert data["funnet"] == 20
    assert data["per_steg"] == [{"steg": "velg_ledd", "presisjon": 0.9, "dekning": 0.8}]


# --- POST /sok (retrieval/) --------------------------------------------------------------------

def test_sok(lag_klient):
    from retrieval import FalskSok
    from schema.python.kontrakt import Kandidat as SKandidat
    from schema.python.kontrakt import Ledd as SLedd
    ledd = SLedd(id=LEDD_18_2, lov_id="LOV-1997-06-13-43", lov_kort="buofl", paragraf="18", ledd_nr=2,
                 tekst="Dagmulkta skal ...", url="https://lovdata.no/lov/1997-06-13-43/§18", begreper=["kj:Dagmulkt"])
    backend = FalskSok([SKandidat(ledd=ledd, kilder=["bm25", "knn"], score=0.7)])
    klient = lag_klient(sokemotor=RetrievalSok(backend))
    svar = klient.post("/sok", json={"tekst": "dagmulkt", "lover": ["LOV-1997-06-13-43"], "k": 5})
    assert svar.status_code == 200, svar.text
    valider("Kandidat", svar.json(), liste=True)
    assert [(k["ledd"]["id"], k["kilder"], k["score"]) for k in svar.json()] == [(LEDD_18_2, ["bm25", "knn"], 0.7)]
    assert backend.kall == [("sok", ("dagmulkt", [], ["LOV-1997-06-13-43"], 5))]


def test_sok_ugyldig_k(klient):
    valider_problem(klient.post("/sok", json={"tekst": "x", "k": 0}), 400)


# --- POST /verifiser ----------------------------------------------------------------------------

class FalskJev:
    """DecisionClient som bare svarer på stotter."""

    def __init__(self, valgt=True, utfall="godta"):
        self.valgt, self.utfall, self.kall = valgt, utfall, []

    def stotter(self, ledd, pastand):
        self.kall.append((ledd.id, pastand))
        return Beslutning(type="STOTTER_PASTAND", valgt=self.valgt, konfidens=0.95, utfall=self.utfall,
                          terskel=0.85, modell="falsk/jev")


def test_verifiser(lag_klient):
    jev = FalskJev()
    klient = lag_klient(verifier_fabrikk=lambda ledd: lag_verifier(jev, ledd))
    svar = klient.post("/verifiser", json={"pastander": [
        {"tekst": "Dagmulkten er 1 promille.", "ledd_id": LEDD_18_2, "sitat": "1 promille av det samla vederlaget"},
        {"tekst": "Dagmulkten er 2 promille.", "ledd_id": LEDD_18_2, "sitat": "2 promille av det samla vederlaget"},
        {"tekst": "Dagmulkt gjeld.", "ledd_id": LEDD_18_2},
        {"tekst": "Finnes ikke.", "ledd_id": "LOV-1997-06-13-43/§99/1"},
    ]})
    assert svar.status_code == 200, svar.text
    data = svar.json()
    valider("Verifisering", data, liste=True)
    assert [v["status"] for v in data] == ["verifisert", "uverifisert", "verifisert", "uverifisert"]
    assert [v["ordrett"] for v in data] == [True, False, True, False]
    # Jev spørres bare når sitatet står ordrett (to av fire).
    assert jev.kall == [(LEDD_18_2, "Dagmulkten er 1 promille."), (LEDD_18_2, "Dagmulkt gjeld.")]


def test_verifiser_krever_minst_en_pastand(klient):
    valider_problem(klient.post("/verifiser", json={"pastander": []}), 422)
