"""llm/ uten nettverk: en falsk send() spiller av Opper-svar."""
import pytest

import llm
from llm.klient import KOSTNAD_FELT
from schema.python.fakta import DagmulktFakta
from schema.python.kontrakt import Anker, Klausul, Ledd

LEDD_ID = "LOV-1997-06-13-43/§18/2"
LEDD_TEKST = "Dersom ikkje høgare mulkt er avtalt, skal dagmulkta vere 1 promille av det samla vederlaget entreprenøren skal ha."
KLAUSUL = Klausul(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G/7.3", nummer="7.3",
                  tekst="Dagmulkten er 0,5 promille av vederlaget per kalenderdag, og løper i inntil 60 dager.",
                  anker=Anker(fra_avsnitt=1, til_avsnitt=1))
LEDD = Ledd(id=LEDD_ID, lov_id="LOV-1997-06-13-43", lov_kort="buofl", paragraf="18", ledd_nr=2,
            tekst=LEDD_TEKST, url="https://lovdata.no/lov/1997-06-13-43/§18")


def _svar(navn, inn, kostnad=0.001):
    return {"stop_reason": "tool_use", "usage": {"input_tokens": 10, "output_tokens": 5}, KOSTNAD_FELT: kostnad,
            "content": [{"type": "thinking", "thinking": "", "signature": "abc"},
                        {"type": "tool_use", "id": "t1", "name": navn, "input": inn}]}


class Opptak:
    def __init__(self, *svar):
        self.svar = list(svar)
        self.sendt = []

    def __call__(self, sti, kropp):
        self.sendt.append((sti, kropp))
        return self.svar.pop(0)


FAKTA_OK = {"sitat": "0,5 promille av vederlaget per kalenderdag", "sats_promille": 0.5, "grunnlag": None,
            "maks_dager": 60, "fast_belop_kr": None, "utelukker_erstatning": None}
FUNN_OK = {"begrunnelse": "Satsen er under lovens minstesats.", "forslag_tekst": "Dagmulkten er 1 promille.",
           "alvorlighet": "hoy",
           "pastander": [{"tekst": "Minstesatsen er 1 promille.",
                          "sitat": {"ledd_id": LEDD_ID, "tekst": "skal dagmulkta vere 1 promille av det samla vederlaget"}}]}


def test_fakta_med_thinking_foran_verktoykallet():
    send = Opptak(_svar("lever_fakta", FAKTA_OK))
    k = llm.lag_klient(send)
    f = k.hent_fakta(KLAUSUL, "kj:Dagmulkt")
    assert isinstance(f, DagmulktFakta)
    assert (f.sats_promille, f.maks_dager, f.klausul_id, f.begrep) == (0.5, 60, KLAUSUL.id, "kj:Dagmulkt")
    kropp = send.sendt[0][1]
    assert kropp["model"] == llm.MODELLER["fakta"]
    skjema = kropp["tools"][0]["input_schema"]
    assert "klausul_id" not in skjema["properties"] and set(skjema["required"]) == set(skjema["properties"])
    assert k.kostnad_usd == pytest.approx(0.001)


def test_ugyldig_svar_gir_ett_nytt_forsok_med_feilen():
    send = Opptak(_svar("lever_fakta", {**FAKTA_OK, "sats_promille": -1}), _svar("lever_fakta", FAKTA_OK))
    f = llm.lag_klient(send).hent_fakta(KLAUSUL, "kj:Dagmulkt")
    assert f.sats_promille == 0.5
    assert "forrige_forsok" in send.sendt[1][1]["messages"][0]["content"]


def test_to_ugyldige_svar_feiler():
    send = Opptak(_svar("lever_fakta", {"sitat": "x"}), _svar("lever_fakta", {"sitat": "x", "ukjent": 1}))
    with pytest.raises(llm.UgyldigUtdata):
        llm.lag_klient(send).hent_fakta(KLAUSUL, "kj:Dagmulkt")
    assert len(send.sendt) == 2


def test_manglende_verktoykall_er_ugyldig():
    tekst = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Hei"}]}
    send = Opptak(tekst, _svar("lever_fakta", FAKTA_OK))
    assert llm.lag_klient(send).hent_fakta(KLAUSUL, "kj:Dagmulkt").sats_promille == 0.5


def test_fremmed_ledd_id_avvises():
    ukjent = {**FUNN_OK, "pastander": [{"tekst": "x", "sitat": {"ledd_id": "LOV-1997-06-13-43/§99/1", "tekst": "x"}}]}
    send = Opptak(_svar("lever_funn", ukjent), _svar("lever_funn", ukjent))
    with pytest.raises(llm.UgyldigUtdata, match="§99"):
        llm.lag_klient(send).skriv_funn(KLAUSUL, [LEDD], "STRIDER_MOT_LOV", [])


def test_skriv_funn_og_ikke_ordrett_sitat_gir_nytt_forsok():
    oversatt = {**FUNN_OK, "pastander": [{"tekst": "x", "sitat": {"ledd_id": LEDD_ID, "tekst": "skal dagmulkten være 1 promille"}}]}
    send = Opptak(_svar("lever_funn", oversatt), _svar("lever_funn", FUNN_OK))
    utkast = llm.lag_klient(send).skriv_funn(KLAUSUL, [LEDD], "STRIDER_MOT_LOV", [])
    assert utkast.pastander[0].sitat.ledd_id == LEDD_ID
    assert send.sendt[0][1]["tools"][0]["input_schema"]["properties"]["pastander"]["items"]["properties"]["sitat"][
        "properties"]["ledd_id"]["enum"] == [LEDD_ID]


def test_eskaler_bruker_thinking_og_sin_modell():
    inn = {"vurdering": "STRIDER_MOT_LOV", "begrunnelse": "b", "usikker": False,
           "sitater": [{"ledd_id": LEDD_ID, "tekst": "1 promille av det samla vederlaget"}]}
    send = Opptak(_svar("lever_vurdering", inn))
    e = llm.lag_klient(send).eskaler([KLAUSUL], [LEDD], "Strider klausulen mot loven?")
    assert e.vurdering == "STRIDER_MOT_LOV"
    kropp = send.sendt[0][1]
    assert kropp["model"] == llm.MODELLER["eskaler"] and kropp["thinking"] == {"type": "adaptive"}


def test_cache_treffer_bare_gyldige_svar():
    send = Opptak(_svar("lever_fakta", FAKTA_OK, kostnad=0.002))
    k = llm.lag_klient(send)
    a = k.hent_fakta(KLAUSUL, "kj:Dagmulkt")
    b = k.hent_fakta(KLAUSUL, "kj:Dagmulkt")
    assert a == b and len(send.sendt) == 1
    assert [c.cachetreff for c in k.kall] == [False, True]
    assert k.kostnad_usd == pytest.approx(0.002)


def test_begrep_uten_faktaklasse():
    with pytest.raises(llm.IngenFaktaklasse):
        llm.lag_klient(Opptak()).hent_fakta(KLAUSUL, "kj:Frist")


def test_falsk_siterer_ordrett():
    f = llm.FalskLLM()
    utkast = f.skriv_funn(KLAUSUL, [LEDD], "STRIDER_MOT_LOV", [])
    assert utkast.pastander[0].sitat.tekst in LEDD_TEKST
    assert f.hent_fakta(KLAUSUL, "kj:Dagmulkt").sitat in KLAUSUL.tekst


def test_fakta_uten_ordrett_sitat_etter_to_forsok_blir_ukjente():
    feillest = {**FAKTA_OK, "sitat": "0,5 promille av vederlaget per dag", "maks_dager": 5}
    send = Opptak(_svar("lever_fakta", feillest), _svar("lever_fakta", feillest))
    f = llm.lag_klient(send).hent_fakta(KLAUSUL, "kj:Dagmulkt")
    assert len(send.sendt) == 2
    assert (f.sats_promille, f.maks_dager, f.klausul_id) == (None, None, KLAUSUL.id)
