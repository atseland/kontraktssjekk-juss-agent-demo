"""G7 retrieval → OpenSearch og Neo4j. Typer B og C.

Krav til implementasjonen (retrieval/__init__.py):
  - OPENSEARCH_INDEKS: indeksdefinisjonen som sendes til OpenSearch
    ({"settings": …, "mappings": {"properties": {felt: {"type": …}}}}). Feltene og typene er
    som i contracts/lagring.yaml, vektoren har dimensjonen derfra, og tekst bruker analyzeren derfra.
  - MAKS_KANDIDATER = 30 (≤ 32, grensen for spørsmål per Jev-forespørsel).
  - NEO4J_RELASJONER: relasjonstypene retrieval spør etter. Et ikke-tomt utvalg av dem i
    lagring.yaml, og HENVISER_TIL er med.
  - lag_retriever(sok, graf, rerank) -> Retriever (contracts/protocols.py FABRIKKER).
    Retrieveren gir aldri mer enn maks kandidater, uansett hva reranker returnerer, beholder
    rekkefølgen fra reranker, og spør grafen om henvisninger fra søketreffene.
"""
from _hjelp import attr_eller_xfail, fabrikk_eller_xfail, felt, les_yaml, modul_eller_xfail, typer

LAGRING = les_yaml("lagring.yaml")
LOV = "LOV-1997-06-13-43"


def _retrieval():
    return modul_eller_xfail("retrieval")


def test_opensearch_indeksen_er_som_i_kontrakten():
    indeks = attr_eller_xfail(_retrieval(), "OPENSEARCH_INDEKS")
    os = LAGRING["opensearch"]
    felter = indeks["mappings"]["properties"]
    assert {k: v["type"] for k, v in felter.items()} == os["felter"]
    assert felter["vektor"]["dimension"] == os["vektor_dimensjon"]
    assert felter["tekst"]["analyzer"] == os["analyzer"]


def test_maks_kandidater():
    maks = attr_eller_xfail(_retrieval(), "MAKS_KANDIDATER")
    assert maks == 30 and maks <= 32


def test_neo4j_relasjoner_finnes_i_kontrakten():
    rel = set(attr_eller_xfail(_retrieval(), "NEO4J_RELASJONER"))
    assert rel, "NEO4J_RELASJONER er tom"
    assert "HENVISER_TIL" in rel
    assert not rel - set(LAGRING["neo4j"]["relasjoner"]), f"ukjente relasjoner: {rel - set(LAGRING['neo4j']['relasjoner'])}"


def test_retrieveren_holder_grensene():
    lag = fabrikk_eller_xfail("retrieval.lag_retriever")
    T = typer()

    def ledd(i):
        return T.Ledd(id=f"{LOV}/§{i}/1", lov_id=LOV, lov_kort="buofl", paragraf=str(i), ledd_nr=1,
                      tekst=f"tekst {i}", url=f"https://lovdata.no/lov/1997-06-13-43/§{i}")

    treff = [T.Kandidat(ledd=ledd(i), kilder=["bm25"], score=1.0 - i / 100) for i in range(1, 61)]
    kall = {}

    class Sok:
        def sok(self, tekst, begreper, lover, k):
            kall["sok"] = (tekst, list(begreper))
            return treff

    class Graf:
        def ledd_for_begrep(self, begreper, lover):
            return []

        def utvid(self, ledd, kanter, dybde=1):
            kall["utvid"] = (list(ledd), list(kanter))
            return []

        def pakrevde_begreper(self, type):
            return []

    class Rerank:
        def rerank(self, sporring, kandidater, topp=30):
            kall["rerank"] = len(kandidater)
            return list(reversed(kandidater))  # ignorerer topp med vilje

    klausul = T.Klausul(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G/4.2", nummer="4.2", tekst="Dagmulkt 0,5 promille.",
                        anker=T.Anker(fra_avsnitt=10, til_avsnitt=12))
    ut = lag(Sok(), Graf(), Rerank()).finn_kandidater(klausul, ["kj:Dagmulkt"], maks=30)

    assert 0 < len(ut) <= 30, f"{len(ut)} kandidater"
    assert kall["sok"][0] and "kj:Dagmulkt" in kall["sok"][1]
    assert "rerank" in kall, "reranker ble ikke brukt"
    assert "utvid" in kall and "HENVISER_TIL" in kall["utvid"][1], "grafen ble ikke spurt om henvisninger"
    ids = [felt(felt(k, "ledd"), "id") for k in ut]
    rekkefolge = [felt(felt(k, "ledd"), "id") for k in reversed(treff)]
    assert ids == [i for i in rekkefolge if i in ids], "rekkefølgen fra reranker er ikke beholdt"
