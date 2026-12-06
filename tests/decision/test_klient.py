"""JevKlient mot en falsk Opper (httpx.MockTransport). Uten nettverk og uten nøkkel."""
import json

import httpx
import pytest

from decision import JevKlient, Kildetekst, MinneCache
from schema.python.kontrakt import Anker, Begrep, Kandidat, Klausul, Kontrakt, Ledd, Playbookregel

KLAUSUL = Klausul(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G/7.3", nummer="7.3", tekst="Dagmulkten er 1 promille per dag.",
                  anker=Anker(fra_avsnitt=1, til_avsnitt=1))


def _ledd(paragraf: str, nr: int) -> Ledd:
    return Ledd(id=f"LOV-1997-06-13-43/§{paragraf}/{nr}", lov_id="LOV-1997-06-13-43", lov_kort="buofl",
                paragraf=paragraf, ledd_nr=nr, tekst=f"Tekst i § {paragraf} ({nr}).",
                url="https://lovdata.no/lov/1997-06-13-43")


class Opper:
    """Svarer på predicate med p fra `p` (per name) og på choice med `valg`."""

    def __init__(self, p=None, valg="SAMSVAR"):
        self.p, self.valg, self.forespørsler = p or {}, valg, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v3/compat/decisions"
        assert request.headers["authorization"] == "Bearer test"
        kropp = json.loads(request.content)
        self.forespørsler.append(kropp)
        svar = []
        for q in kropp["questions"]:
            if q["type"] == "predicate":
                svar.append({"type": "predicate", "name": q["name"], "probability": self.p.get(q["name"], 0.1)})
            else:
                svar.append({"type": "choice", "name": q["name"], "choice": self.valg, "confidence": 0.9,
                             "probabilities": [{"value": self.valg, "probability": 0.9}]})
        return httpx.Response(200, json={"answers": svar},
                              headers={"x-opper-cost": "0.00002", "x-generation-id": "gen_1"})


def _klient(opper, **kw):
    return JevKlient(transport=httpx.MockTransport(opper), base_url="https://opper.test", nokkel=lambda: "test",
                     modell="typesafe/jev-1.14.0", **kw)


def test_klassifiser_spor_per_begrep_med_etiketter():
    opper = Opper({"kj:Dagmulkt": 0.97})
    b = _klient(opper).klassifiser(KLAUSUL)
    assert b.valgt == ["kj:Dagmulkt"] and b.type == "KLASSIFISER_BEGREP" and b.utfall == "godta"
    kropp = opper.forespørsler[0]
    assert kropp["input"] == "[7.3] Dagmulkten er 1 promille per dag."
    dagmulkt = next(q for q in kropp["questions"] if q["name"] == "kj:Dagmulkt")
    assert "Dagmulkt ved forsinkelse" in dagmulkt["instructions"] and "forsinkelsesmulkt" in dagmulkt["instructions"]


def test_velg_ledd_deler_opp_i_kall_paa_hoyst_32():
    ledd = [_ledd(str(p), n) for p in range(1, 9) for n in range(1, 6)]  # 40 ledd
    opper = Opper({ledd[3].id: 0.95})
    kandidater = [Kandidat(ledd=lv, kilder=["bm25"], score=1.0) for lv in ledd + ledd[:2]]  # med duplikater
    b = _klient(opper).velg_ledd(KLAUSUL, kandidater)
    assert [len(f["questions"]) for f in opper.forespørsler] == [32, 8]
    assert b.valgt == [ledd[3].id]
    assert all(lv.id in opper.forespørsler[0]["input"] for lv in ledd)


def test_velg_ledd_uten_kandidater_avstaar_uten_kall():
    opper = Opper()
    b = _klient(opper).velg_ledd(KLAUSUL, [])
    assert b.valgt == [] and b.utfall == "avsta" and not opper.forespørsler


def test_vurder_har_fire_valg_og_reglene_i_sporsmalet():
    opper = Opper(valg="AVVIK_PLAYBOOK")
    regel = Playbookregel(id="P-DM-01", begrep="kj:Dagmulkt", beskrivelse="Dagmulkt minst 1 promille",
                          alvorlighet="middels")
    b = _klient(opper).vurder(KLAUSUL, [_ledd("18", 2)], [regel])
    q = opper.forespørsler[0]["questions"][0]
    assert [c["value"] for c in q["choices"]] == ["SAMSVAR", "STRIDER_MOT_LOV", "AVVIK_PLAYBOOK", "KAN_IKKE_AVGJORES"]
    assert "P-DM-01" in q["choices"][2]["description"] and "P-DM-01" not in opper.forespørsler[0]["input"]
    assert b.valgt == "AVVIK_PLAYBOOK" and b.utfall == "godta"


def test_stotter_har_pastanden_bare_i_instruksjonen():
    opper = Opper({"stotter": 0.92})
    b = _klient(opper).stotter(_ledd("18", 2), "Dagmulkten er minst 1 promille.")
    kropp = opper.forespørsler[0]
    assert kropp["input"] == "[LOV-1997-06-13-43/§18/2] Tekst i § 18 (2)."
    assert "Dagmulkten er minst 1 promille." in kropp["questions"][0]["instructions"]
    assert b.valgt is True and b.utfall == "godta"


def test_regulerer_sender_alle_klausulene():
    opper = Opper({"regulerer": 0.99})
    k2 = KLAUSUL.model_copy(update={"id": "01JF3K7Q2M8V4X6Z9B1C3D5E7G/8.1", "tekst": "Garanti stilles."})
    kontrakt = Kontrakt(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G", filnavn="k.docx", sha256="0" * 64,
                        type="buofl_oppforing", klausuler=[KLAUSUL, k2])
    b = _klient(opper).regulerer(kontrakt, Begrep(id="kj:Garanti", pref_label="Garanti for oppfylling"))
    assert "[7.3]" in opper.forespørsler[0]["input"] and "[8.1] Garanti stilles." in opper.forespørsler[0]["input"]
    assert b.valgt is True


def test_cache_og_kostnad():
    opper, cache = Opper({"stotter": 0.92}), MinneCache()
    k = _klient(opper, cache=cache)
    k.stotter(_ledd("18", 2), "X")
    k.stotter(_ledd("18", 2), "X")
    assert len(opper.forespørsler) == 1
    assert k.teller.sum_usd == pytest.approx(0.00002)
    assert [c.fra_cache for c in k.teller.kall] == [False, True]
    assert k.teller.generasjons_ider == ["gen_1", "gen_1"]


def test_http_feil_kastes():
    k = JevKlient(transport=httpx.MockTransport(lambda r: httpx.Response(500)), base_url="https://opper.test",
                  nokkel=lambda: "test")
    with pytest.raises(httpx.HTTPStatusError):
        k.stotter(_ledd("18", 2), "X")


def test_manglende_svar_teller_som_refusal():
    def opper(request):
        return httpx.Response(200, json={"answers": []})
    k = JevKlient(transport=httpx.MockTransport(opper), base_url="https://opper.test", nokkel=lambda: "test")
    b = k.velg_ledd(KLAUSUL, [Kandidat(ledd=_ledd("18", 2), kilder=["bm25"], score=1.0)])
    assert b.valgt == [] and b.konfidens == 0.0 and b.utfall == "eskaler"


def test_kildetekst_kan_ikke_lages_av_streng():
    with pytest.raises(TypeError):
        Kildetekst("tekst")
    with pytest.raises(TypeError):
        Kildetekst.fra_klausul("tekst")
    assert (Kildetekst.fra_klausul(KLAUSUL) + Kildetekst.fra_ledd(_ledd("18", 2))).merker == [
        "7.3", "LOV-1997-06-13-43/§18/2"]


def test_konstruktor_uten_argumenter_henter_ikke_nokkel():
    def feil():
        raise AssertionError("nøkkelen skal ikke hentes før første kall")
    JevKlient(nokkel=feil)
