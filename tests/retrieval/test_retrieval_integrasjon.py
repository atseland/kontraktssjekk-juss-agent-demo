"""retrieval/ mot de levende lagrene (bare lesing). Hoppes over når tjenestene ikke svarer.

Ingen av testene her kaller Opper; det gjør kvalitetsprøven (`uv run python -m retrieval.royktest`).
"""
import socket
from urllib.parse import urlparse

import httpx
import pytest

from config import innstillinger
from retrieval import OPENSEARCH_INDEKS, Neo4jGraf, hent_ledd, hent_ledd_mange
from retrieval.ledd import ledd_fra_indeks

T = innstillinger()["tjenester"]
LOV = "LOV-1997-06-13-43"


def _svarer(url: str) -> bool:
    try:
        u = urlparse(url)
        with socket.create_connection((u.hostname, u.port), timeout=0.5):
            return True
    except OSError:
        return False


pytestmark = [pytest.mark.integrasjon,
              pytest.mark.skipif(not all(_svarer(T[n]) for n in ("postgres_url", "opensearch_url", "neo4j_url")),
                                 reason="Postgres, OpenSearch eller Neo4j kjører ikke")]


def _uten_tomme(d):
    """Den levende mappingen har `"parameters": {}` i method; fjern tomme ordbøker før sammenligning."""
    if isinstance(d, dict):
        return {k: _uten_tomme(v) for k, v in d.items() if v != {}}
    return d


def test_indeksdefinisjonen_er_lik_den_ingest_opprettet():
    # retrieval/konstanter.py og ingest/last.py har hver sin kopi av definisjonen. Denne testen fanger avvik.
    levende = httpx.get(f"{T['opensearch_url']}/ledd/_mapping").json()["ledd"]["mappings"]
    assert _uten_tomme(levende["properties"]) == OPENSEARCH_INDEKS["mappings"]["properties"]
    assert levende["_meta"]["embedding_modell"] == innstillinger()["modeller"]["embedding"]
    assert levende["_meta"]["dimensjon"] == OPENSEARCH_INDEKS["mappings"]["properties"]["vektor"]["dimension"]
    innst = httpx.get(f"{T['opensearch_url']}/ledd/_settings").json()["ledd"]["settings"]["index"]
    for k, v in OPENSEARCH_INDEKS["settings"]["index"].items():
        assert str(innst[k]).lower() == str(v).lower(), k


def test_ledd_fra_indeksen_er_like_ledd_fra_postgres():
    """Lov, ledd_nr, url og begreper som avledes fra indeksen, er de samme som i Postgres, for alle ledd."""
    svar = httpx.post(f"{T['opensearch_url']}/ledd/_search",
                      json={"size": 5000, "_source": {"excludes": ["vektor"]}, "query": {"match_all": {}}}).json()
    fra_indeks = {h["_source"]["id"]: ledd_fra_indeks(h["_source"]) for h in svar["hits"]["hits"]}
    fra_pg = hent_ledd_mange(list(fra_indeks))
    assert set(fra_pg) == set(fra_indeks)
    ulike = [i for i in fra_indeks if fra_indeks[i] != fra_pg[i]]
    assert not ulike, f"{len(ulike)} ulike, f.eks. {ulike[:3]}"


def test_hent_ledd():
    leddet = hent_ledd(f"{LOV}/§18/2")
    assert leddet.lov_kort == "buofl" and "kj:Dagmulkt" in leddet.begreper and leddet.tekst
    with pytest.raises(KeyError):
        hent_ledd(f"{LOV}/§999/1")


@pytest.fixture(scope="module")
def graf():
    g = Neo4jGraf()
    yield g
    g.lukk()


def test_ledd_for_begrep_tar_med_bredere(graf):
    ider = graf.ledd_for_begrep(["kj:Dagmulkt"], [LOV])
    assert ider[:3] == [f"{LOV}/§18/1", f"{LOV}/§18/2", f"{LOV}/§18/3"]  # direkte først
    assert f"{LOV}/§10/1" in ider  # kj:Frist via BREDERE
    assert graf.ledd_for_begrep(["kj:Dagmulkt"], ["LOV-1992-07-03-93"]) == []


def test_utvid_folger_henvisninger_begge_veier_og_paragrafer(graf):
    ut = dict(graf.utvid([f"{LOV}/§12/4"], ["HENVISER_TIL"], 1))
    assert ut[f"{LOV}/§47/3"] == [f"{LOV}/§12/4", f"{LOV}/§47/3"]  # ut til ledd
    assert f"{LOV}/§47/2" in dict(graf.utvid([f"{LOV}/§12/4"], ["HENVISER_TIL"], 1))  # «§ 47 andre … ledd»
    inn = dict(graf.utvid([f"{LOV}/§47/3"], ["HENVISER_TIL"], 1))
    assert f"{LOV}/§12/4" in inn  # inn fra ledd
    with pytest.raises(ValueError):
        graf.utvid([f"{LOV}/§12/4"], ["SLETT"], 1)


def test_pakrevde_begreper(graf):
    b = {x.id: x for x in graf.pakrevde_begreper("buofl_oppforing")}
    assert {"kj:Dagmulkt", "kj:Garanti", "kj:Avbestilling"} <= set(b)
    assert "kj:Endring" not in b
    assert b["kj:Dagmulkt"].bredere == "kj:Frist"
