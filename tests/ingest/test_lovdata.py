"""Parseren mot det ekte Lovdata-arkivet (stikkprøver), henvisningene og ID-formatet.

Testene som trenger arkivet, hoppes over hvis det ikke ligger i .data/lovdata/
(hentes av `make ingest`).
"""
import pytest

from ingest import lag_ledd_id
from ingest.henvisninger import finn_henvisninger
from ingest.lovdata import ARKIV_FIL, LOVER, les_lovene


def test_lag_ledd_id():
    assert lag_ledd_id("LOV-1997-06-13-43", "18", 2) == "LOV-1997-06-13-43/§18/2"
    assert lag_ledd_id("LOV-1992-07-03-93", "4-19", 1) == "LOV-1992-07-03-93/§4-19/1"
    assert lag_ledd_id("LOV-1997-06-13-43", "1a", 1) == "LOV-1997-06-13-43/§1a/1"


@pytest.fixture(scope="module")
def ledd():
    if not ARKIV_FIL.exists():
        pytest.skip("Lovdata-arkivet er ikke hentet")
    return {lag_ledd_id(x.lov_id, x.paragraf, x.ledd_nr): x for _, lov in les_lovene() for x in lov.ledd}


def test_alle_lovene_har_ledd(ledd):
    for k in LOVER:
        assert any(i.startswith(k.id + "/") for i in ledd), k.kort


def test_buofl_18_2(ledd):
    t = ledd["LOV-1997-06-13-43/§18/2"].tekst
    assert t.startswith("Dersom ikkje høgare mulkt er avtalt, skal dagmulkta vere 1 promille")
    assert t.endswith("Dagmulkt kan ikkje krevjast for meir enn 100 dagar.")
    assert ledd["LOV-1997-06-13-43/§18/2"].paragraf_tittel == "Dagmulkt"


def test_buofl_47_1_har_bokstavpunktene(ledd):
    t = ledd["LOV-1997-06-13-43/§47/1"].tekst
    assert " a. verdien av arbeid" in t and " b. det ikkje kviler" in t
    assert t.endswith("c. minst ein tiandedel av vederlaget ikkje skal betalast før overtakinga.")


def test_endringsnotat_lekker_ikke(ledd):
    # § 47 har «Endra med lover 10 des 2010 …» rett etter tredje ledd.
    assert ledd["LOV-1997-06-13-43/§47/3"].tekst.endswith("§ 12 sjette og sjuande ledd gjeld tilsvarande.")
    assert not any("Endra med lov" in x.tekst or "Endret ved lov" in x.tekst for x in ledd.values())


def test_buofl_1a_finnes(ledd):
    assert "LOV-1997-06-13-43/§1a/1" in ledd


def test_avhl_4_19_nummererte_ledd(ledd):
    assert ledd["LOV-1992-07-03-93/§4-19/2"].tekst.startswith("Reklamasjon kan likevel seinast skje 5 år")
    assert "LOV-1992-07-03-93/§4-19/4" in ledd and "LOV-1992-07-03-93/§4-19/5" not in ledd
    assert not ledd["LOV-1992-07-03-93/§4-19/1"].tekst.startswith("(1)")


def test_hvtjl_og_avtl_36(ledd):
    assert ledd["LOV-1989-06-16-63/§9/4"].tekst == "Om pristillegg for tilleggsarbeid gjelder § 33."
    assert ledd["LOV-1918-05-31-4/§36/1"].tekst.startswith("En avtale kan helt eller delvis settes til side")


def test_fotnotemerke_lekker_ikke(ledd):
    assert ledd["LOV-1989-06-16-63/§48/1"].tekst.endswith("fastsetter.")


def test_henvisninger():
    pi = {"LOV-1997-06-13-43": {"1", "1a", "12", "47"}, "LOV-1992-07-03-93": {"4-19"}}
    h, _ = finn_henvisninger("LOV-1997-06-13-43", "47", 3,
                             "Sjølv om vilkåra i første ledd bokstav a og b ikkje er oppfylte, kan det avtalast "
                             "… § 12 sjette og sjuande ledd gjeld tilsvarande, jf. § 1 a.", pi)
    assert {x.til for x in h} == {"LOV-1997-06-13-43/§47/1", "LOV-1997-06-13-43/§12/6",
                                  "LOV-1997-06-13-43/§12/7", "LOV-1997-06-13-43/§1a"}
    h, utenfor = finn_henvisninger("LOV-1997-06-13-43", "1", 1,
                                   "jf. avhendingslova § 4-19 og lov 13. mai 1988 nr. 27 om kjøp § 74 første ledd", pi)
    assert [x.til for x in h] == ["LOV-1992-07-03-93/§4-19"] and utenfor == 1


def test_konstantene_har_belegg_i_lovteksten(ledd):
    from ingest.konstanter import kontroller
    kontroller({i: x.tekst for i, x in ledd.items()})


def test_begrep_ledd_fra_ontologi_og_manuell_tabell(ledd):
    from collections import defaultdict

    from ingest.begreper import begrep_ledd, les_begreper
    ledd_i = defaultdict(list)
    for x in ledd.values():
        ledd_i[(x.lov_id, x.paragraf)].append(x.ledd_nr)
    par = {(b, i) for b, i, _ in begrep_ledd(les_begreper(), ledd_i)}
    assert ("kj:Dagmulkt", "LOV-1997-06-13-43/§18/2") in par
    assert ("kj:Prisstigning", "LOV-1997-06-13-43/§41/6") in par
    assert ("kj:Prisstigning", "LOV-1997-06-13-43/§41/3") not in par
    assert ("kj:Mangel", "LOV-1997-06-13-43/§28/1") in par   # bare i den manuelle tabellen (§§ 25–33)
