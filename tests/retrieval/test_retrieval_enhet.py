"""retrieval/ uten nettverk: retrieveren med faker, OpenSearchSok og OpperReranker mot httpx.MockTransport."""
import json

import httpx
import pytest

from retrieval import (
    MAKS_KANDIDATER,
    POOL,
    FalskGraf,
    FalskReranker,
    FalskSok,
    OpenSearchSok,
    OpperHttp,
    OpperReranker,
    lag_retriever,
)
from retrieval.ledd import ledd_fra_indeks
from schema.python.kontrakt import Anker, Begrep, Kandidat, Klausul, Ledd

LOV = "LOV-1997-06-13-43"
KLAUSUL = Klausul(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G/10.3", nummer="10.3", overskrift="Dagmulkt",
                  tekst="Dagmulkt er 1 promille per dag.", anker=Anker(fra_avsnitt=1, til_avsnitt=1))


def _ledd(p: str, nr: int = 1) -> Ledd:
    return Ledd(id=f"{LOV}/§{p}/{nr}", lov_id=LOV, lov_kort="buofl", paragraf=p, ledd_nr=nr, tekst=f"tekst {p} {nr}",
                url=f"https://lovdata.no/lov/1997-06-13-43/§{p}")


def _kandidat(p: str, nr: int = 1, kilder=("bm25",), score=1.0) -> Kandidat:
    return Kandidat(ledd=_ledd(p, nr), kilder=list(kilder), score=score)


def _verdier(k: Kandidat) -> list[str]:
    return [getattr(x, "value", x) for x in k.kilder]


# --- retrieveren ---------------------------------------------------------------------------------

def test_begrep_sok_og_graf_slaas_sammen_med_kilder_og_sti():
    sok = FalskSok([_kandidat("18", 2, ("bm25", "knn")), _kandidat("17", 1, ("knn",))])
    graf = FalskGraf(begrep_ledd={"kj:Dagmulkt": [f"{LOV}/§18/2", f"{LOV}/§18/1"]},
                     naboer={f"{LOV}/§18/1": [f"{LOV}/§14/3"]})
    oppslag_kall = []

    def oppslag(ider):
        oppslag_kall.append(list(ider))
        return {i: _ledd(i.split("§")[1].split("/")[0], int(i.rsplit("/", 1)[1])) for i in ider}

    r = lag_retriever(sok, graf, FalskReranker())
    r._ledd_oppslag = oppslag
    ut = r.finn_kandidater(KLAUSUL, ["kj:Dagmulkt"])
    per_id = {k.ledd.id: k for k in ut}

    assert _verdier(per_id[f"{LOV}/§18/2"]) == ["begrep", "bm25", "knn"]
    assert _verdier(per_id[f"{LOV}/§18/1"]) == ["begrep"]
    assert _verdier(per_id[f"{LOV}/§14/3"]) == ["graf"]
    assert per_id[f"{LOV}/§14/3"].graf_sti == [f"{LOV}/§18/1", f"{LOV}/§14/3"]
    # Bare ledd som søket ikke ga, slås opp.
    assert sorted(oppslag_kall[0]) == sorted([f"{LOV}/§18/1", f"{LOV}/§14/3"])
    # Søket får overskrift + tekst, begrepene og POOL.
    tekst, begreper, lover, k = sok.kall[0][1]
    assert tekst.startswith("Dagmulkt\n") and begreper == ["kj:Dagmulkt"] and lover == [] and k == POOL
    assert graf.kall[1][1][1] == ["HENVISER_TIL"]


def test_pool_er_hoyst_60_og_ut_hoyst_maks():
    sok = FalskSok([_kandidat(str(i)) for i in range(1, 100)])
    rerank = FalskReranker()
    r = lag_retriever(sok, FalskGraf(), rerank)
    assert len(r.finn_kandidater(KLAUSUL, [], maks=100)) == MAKS_KANDIDATER
    assert rerank.kall[0][1][1] == POOL
    assert len(r.finn_kandidater(KLAUSUL, [], maks=5)) == 5


def test_begrepsledd_kommer_med_selv_om_soket_fyller_poolen():
    sok = FalskSok([_kandidat(str(i)) for i in range(1, 61)])
    graf = FalskGraf(begrep_ledd={"kj:Garanti": [f"{LOV}/§12/3"]})
    r = lag_retriever(sok, graf, FalskReranker())
    r._ledd_oppslag = lambda ider: {i: _ledd("12", 3) for i in ider}
    ut = r.finn_kandidater(KLAUSUL, ["kj:Garanti"])
    assert ut[0].ledd.id == f"{LOV}/§12/3"


def test_falsk_graf_pakrevde_begreper():
    g = FalskGraf(begreper=[Begrep(id="kj:Dagmulkt", pref_label="Dagmulkt", pakrevd_i=["buofl_oppforing"]),
                            Begrep(id="kj:Endring", pref_label="Endring")])
    assert [b.id for b in g.pakrevde_begreper("buofl_oppforing")] == ["kj:Dagmulkt"]


# --- OpenSearchSok og OpperReranker mot falske tjenester -------------------------------------------

def _dok(p, nr, begreper=()):
    return {"_source": {"id": f"{LOV}/§{p}/{nr}", "lov_kort": "buofl", "paragraf": p, "begreper": list(begreper),
                        "tekst": f"tekst {p}"}}


def _opper(svar_for_sti, kall):
    def h(req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "Bearer test"
        kall.append((req.url.path, json.loads(req.content)))
        return httpx.Response(200, json=svar_for_sti[req.url.path], headers={"x-generation-cost": "0.001"})
    return OpperHttp(base_url="https://opper.test", nokkel=lambda: "test", transport=httpx.MockTransport(h))


def test_sok_slaar_sammen_bm25_og_knn_med_rrf_og_filter():
    opper_kall, os_kall = [], []
    opper = _opper({"/v3/compat/embeddings": {"data": [{"index": 0, "embedding": [0.1] * 1024}]}}, opper_kall)

    def os(req: httpx.Request) -> httpx.Response:
        kropp = json.loads(req.content)
        os_kall.append(kropp)
        treff = [_dok("18", 2, ["kj:Dagmulkt"]), _dok("18", 1)] if "bool" in kropp["query"] else [_dok("17", 1),
                                                                                                    _dok("18", 2)]
        return httpx.Response(200, json={"hits": {"hits": treff}})

    s = OpenSearchSok(url="http://os.test", opper=opper, modell="m", transport=httpx.MockTransport(os))
    ut = s.sok("dagmulkt", ["kj:Dagmulkt"], [LOV], 10)

    assert ut[0].ledd.id == f"{LOV}/§18/2"  # i begge listene
    assert _verdier(ut[0]) == ["begrep", "bm25", "knn"]
    assert {k.ledd.id: _verdier(k) for k in ut}[f"{LOV}/§17/1"] == ["knn"]
    bm25, knn = os_kall
    assert bm25["query"]["bool"]["filter"][0]["bool"]["should"] == [{"prefix": {"id": f"{LOV}/"}}]
    assert bm25["query"]["bool"]["should"][0]["terms"]["begreper"] == ["kj:Dagmulkt"]
    assert knn["query"]["knn"]["vektor"]["k"] >= 100 and "filter" in knn["query"]["knn"]["vektor"]
    assert ut[0].ledd.url == "https://lovdata.no/lov/1997-06-13-43/§18" and ut[0].ledd.ledd_nr == 2
    # Samme tekst embeddes bare én gang.
    s.sok("dagmulkt", [], [], 10)
    assert len(opper_kall) == 1 and opper.teller.sum_usd == 0.001


def test_rerank_sorterer_setter_score_og_kutter():
    kall = []
    opper = _opper({"/v3/rerank": {"results": [{"index": 1, "relevance_score": 0.9},
                                               {"index": 0, "relevance_score": 0.2}]}}, kall)
    ut = OpperReranker(opper=opper, modell="m").rerank("q", [_kandidat("1"), _kandidat("2")], topp=1)
    assert [k.ledd.paragraf for k in ut] == ["2"] and ut[0].score == 0.9
    assert kall[0][1]["documents"][0].startswith("buofl § 1 (1): ") and kall[0][1]["top_n"] == 1


def test_ledd_fra_indeks_avleder_lov_og_url():
    leddet = ledd_fra_indeks({"id": "LOV-1992-07-03-93/§4-19/1", "lov_kort": "avhl", "tekst": "x", "begreper": []})
    assert (leddet.lov_id, leddet.paragraf, leddet.ledd_nr) == ("LOV-1992-07-03-93", "4-19", 1)
    assert leddet.url == "https://lovdata.no/lov/1992-07-03-93/§4-19"


def test_ledd_som_postgres_ikke_har_gir_feil():
    r = lag_retriever(FalskSok(), FalskGraf(begrep_ledd={"kj:Garanti": [f"{LOV}/§12/3"]}), FalskReranker())
    r._ledd_oppslag = lambda ider: {}
    with pytest.raises(LookupError):
        r.finn_kandidater(KLAUSUL, ["kj:Garanti"])
