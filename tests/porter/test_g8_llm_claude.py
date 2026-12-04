"""G8 llm → Claude via Opper. Type C.

Krav til implementasjonen (llm/__init__.py):
  - valider_sitater(sitater: list[dict], tillatte_ledd: set[str]) -> None
    Gir ValueError hvis et sitat har ledd_id som ikke var blant kandidatene modellen fikk,
    eller som ikke følger LeddId-mønsteret. Kjøres på hvert svar fra modellen.
  - MODELLER: {"fakta": …, "skriv": …, "eskaler": …}. Alle er Opper-ID-er som starter med "anthropic/".
  - lag_klient(send) -> LLMClient (contracts/protocols.py FABRIKKER). send(sti, kropp) gjør én
    HTTP-forespørsel. Hver metode sender til /v3/compat/v1/messages med modellen for sin rolle.
"""
import pytest

from _hjelp import attr_eller_xfail, fabrikk_eller_xfail, modul_eller_xfail, typer

KJENT = "LOV-1997-06-13-43/§18/2"
ROLLER = {"hent_fakta": "fakta", "skriv_funn": "skriv", "eskaler": "eskaler"}


def _llm():
    return modul_eller_xfail("llm")


def test_godtar_kjente_ledd():
    valider = attr_eller_xfail(_llm(), "valider_sitater")
    valider([{"ledd_id": KJENT, "tekst": "Dagmulkta skal vere"}], {KJENT})


@pytest.mark.parametrize("ledd_id", ["LOV-1997-06-13-43/§99/1", "§18 andre ledd", ""])
def test_avviser_ukjente_ledd(ledd_id):
    valider = attr_eller_xfail(_llm(), "valider_sitater")
    with pytest.raises(ValueError):
        # "§18 andre ledd" står blant de tillatte, men har feil format og skal likevel avvises.
        valider([{"ledd_id": ledd_id, "tekst": "x"}], {KJENT, ledd_id} if ledd_id.startswith("§") else {KJENT})


def test_modellene_gaar_via_opper():
    modeller = attr_eller_xfail(_llm(), "MODELLER")
    assert set(modeller) == set(ROLLER.values())
    for rolle, m in modeller.items():
        assert m.startswith("anthropic/"), f"{rolle}: {m} er ikke en Opper-modell-id for Claude"


class _Stopp(Exception):
    pass


@pytest.mark.parametrize("metode", sorted(ROLLER))
def test_klienten_sender_til_opper_med_riktig_modell(metode):
    modeller = attr_eller_xfail(_llm(), "MODELLER")
    lag = fabrikk_eller_xfail("llm.lag_klient")
    T = typer()
    sendt = []

    def send(sti, kropp):
        sendt.append((sti, kropp))
        raise _Stopp

    klausul = T.Klausul(id="01JF3K7Q2M8V4X6Z9B1C3D5E7G/4.2", nummer="4.2", tekst="Dagmulkt 0,5 promille.",
                        anker=T.Anker(fra_avsnitt=10, til_avsnitt=12))
    ledd = T.Ledd(id=KJENT, lov_id="LOV-1997-06-13-43", lov_kort="buofl", paragraf="18", ledd_nr=2,
                  tekst="Dagmulkta skal vere 1 promille av det samla vederlaget.", url="https://lovdata.no/lov/1997-06-13-43/§18")
    args = {"hent_fakta": (klausul, "kj:Dagmulkt"),
            "skriv_funn": (klausul, [ledd], "STRIDER_MOT_LOV", []),
            "eskaler": ([klausul], [ledd], "Strider klausulen mot loven?")}[metode]
    with pytest.raises(_Stopp):
        getattr(lag(send), metode)(*args)
    assert len(sendt) == 1
    sti, kropp = sendt[0]
    assert sti.endswith("/v3/compat/v1/messages"), sti
    assert kropp["model"] == modeller[ROLLER[metode]]
