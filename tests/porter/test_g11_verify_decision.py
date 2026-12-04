"""G11 verify → decision. Typer C og E. Kildekontrollen.

Krav til implementasjonen (verify/__init__.py):
  - lag_verifier(beslutning, ledd) -> Verifier (contracts/protocols.py FABRIKKER).
    beslutning er en DecisionClient, ledd(ledd_id) -> Ledd slår opp lovteksten.
  - verifiser(sitat, pastand) gir status "verifisert" bare når sitatet står ordrett i leddet
    OG Jev svarer at leddet støtter påstanden med valgt=True og utfall "godta".
    Alt annet gir "uverifisert": tekstbom, valgt=False, eskaler og avsta.
"""
import pytest

from _hjelp import fabrikk_eller_xfail, felt, typer

LEDD_ID = "LOV-1997-06-13-43/§18/2"
# Forkortet testtekst med riktige tall (buofl § 18 andre ledd), ikke ordrett lovtekst.
TEKST = "Dagmulkta skal vere 1 promille av det samla vederlaget, dersom ikkje høgare mulkt er avtalt."


def _beslutning(T, valgt, utfall, konfidens):
    return T.Beslutning(type="STOTTER_PASTAND", valgt=valgt, konfidens=konfidens, utfall=utfall,
                        terskel=0.85, modell="typesafe/jev-1.14.0")


TILFELLER = [
    ("ordrett og støttet", "1 promille av det samla vederlaget", (True, "godta", 0.95), "verifisert"),
    ("tekstbom", "2 promille av det samla vederlaget", (True, "godta", 0.95), "uverifisert"),
    ("Jev sier nei", "1 promille av det samla vederlaget", (False, "godta", 0.95), "uverifisert"),
    ("Jev er usikker", "1 promille av det samla vederlaget", (True, "eskaler", 0.6), "uverifisert"),
    ("Jev avstår", "1 promille av det samla vederlaget", (None, "avsta", 0.0), "uverifisert"),
]


@pytest.mark.parametrize("navn,sitattekst,svar,forventet", TILFELLER, ids=[t[0] for t in TILFELLER])
def test_verifiseringen(navn, sitattekst, svar, forventet):
    lag = fabrikk_eller_xfail("verify.lag_verifier")
    T = typer()

    class Beslutning:
        def stotter(self, ledd, pastand):
            return _beslutning(T, *svar)

        def klassifiser(self, klausul): raise AssertionError
        def velg_ledd(self, klausul, kandidater): raise AssertionError
        def vurder(self, klausul, ledd, regler): raise AssertionError
        def regulerer(self, kontrakt, begrep): raise AssertionError

    def ledd(ledd_id):
        assert ledd_id == LEDD_ID
        return T.Ledd(id=LEDD_ID, lov_id="LOV-1997-06-13-43", lov_kort="buofl", paragraf="18", ledd_nr=2,
                      tekst=TEKST, url="https://lovdata.no/lov/1997-06-13-43/§18")

    v = lag(Beslutning(), ledd).verifiser(T.Sitat(ledd_id=LEDD_ID, tekst=sitattekst), "Dagmulkten er 1 promille av vederlaget.")
    assert felt(v, "status") == forventet
