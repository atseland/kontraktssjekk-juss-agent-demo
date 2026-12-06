"""Kildekontrollen (normalisering), playbook-innlesing og skillet mellom lov- og playbookbrudd."""
import pytest

from playbook import PlaybookFeil, les_playbook, valider
from schema.python.kontrakt import Beslutning, Ledd, Sitat
from verify import lag_verifier, lovbrudd, normaliser, ordrett, playbookbrudd
from verify.kildekontroll import Kildekontroll

LEDD_ID = "LOV-1997-06-13-43/§18/1"
# Ordrett fra Lovdata-uttrekket, med mellomrommet foran komma.
TEKST = ("Dersom overtaking ikkje kan skje til den tida forbrukaren har rett til å krevje etter "
         "§§ 10 og 11 , kan forbrukaren krevje dagmulkt for kvar dag forseinkinga varer.")


class Jev:
    def __init__(self, valgt=True, utfall="godta"):
        self.valgt, self.utfall, self.kall = valgt, utfall, 0

    def stotter(self, ledd, pastand):
        self.kall += 1
        return Beslutning(type="STOTTER_PASTAND", valgt=self.valgt, konfidens=0.9, utfall=self.utfall,
                          terskel=0.85, modell="test")


def _ledd(ledd_id):
    if ledd_id != LEDD_ID:
        raise KeyError(ledd_id)
    return Ledd(id=LEDD_ID, lov_id="LOV-1997-06-13-43", lov_kort="buofl", paragraf="18", ledd_nr=1,
                tekst=TEKST, url="https://lovdata.no/lov/1997-06-13-43/§18")


@pytest.mark.parametrize("sitat", [
    "etter §§ 10 og 11, kan forbrukaren",            # mellomrom foran komma
    "«kan forbrukaren krevje dagmulkt»",              # anførselstegn
    "KAN FORBRUKAREN  KREVJE\nDAGMULKT.",             # store bokstaver, linjeskift, punktum
])
def test_ordrett_etter_normalisering(sitat):
    assert ordrett(sitat, TEKST)


def test_streker_normaliseres():
    assert normaliser("§§ 52 – 54") == normaliser("§§ 52 - 54")


def test_tomt_sitat_er_ikke_ordrett():
    assert not ordrett(" . ", TEKST)


def test_verifisert_krever_ordrett_og_stotte():
    v = lag_verifier(Jev(), _ledd).verifiser(Sitat(ledd_id=LEDD_ID, tekst="krevje dagmulkt for kvar dag"), "p")
    assert (v.ordrett, v.status) == (True, "verifisert")


def test_tekstbom_spor_ikke_jev():
    jev = Jev()
    v = lag_verifier(jev, _ledd).verifiser(Sitat(ledd_id=LEDD_ID, tekst="krevje dagbot"), "p")
    assert (v.ordrett, v.status, jev.kall) == (False, "uverifisert", 0)


def test_ukjent_ledd_er_uverifisert():
    v = lag_verifier(Jev(), _ledd).verifiser({"ledd_id": "LOV-1997-06-13-43/§99/1", "tekst": "x"}, "p")
    assert v.status == "uverifisert"


# ---- playbook -----------------------------------------------------------------------------

def test_playbooken_lastes_og_er_playbookregler():
    regler = les_playbook()
    assert 6 <= len(regler) <= 12
    assert all(r.id.startswith("P-") for r in regler)


def _regel(**over):
    r = {"id": "P-XX-01", "begrep": "kj:Dagmulkt", "beskrivelse": "b", "alvorlighet": "lav",
         "betingelse": {"felt": "sats_promille", "operator": ">=", "verdi": 1}}
    r.update(over)
    return r


@pytest.mark.parametrize("feil", [
    {"begrep": "kj:Finnesikke"},
    {"betingelse": {"felt": "tak_prosent", "operator": ">=", "verdi": 10}},
    {"betingelse": {"felt": "sats_promille", "operator": "~", "verdi": 1}},
    {"betingelse": {"felt": "sats_promille", "operator": ">=", "verdi": "mye"}},
    {"instruksjon": "begge"},
    {"betingelse": None},
    {"id": "R-DM-99"},
    {"alvorlighet": "kritisk"},
])
def test_ugyldig_playbook_stopper_innlesingen(feil):
    with pytest.raises(PlaybookFeil):
        valider([_regel(**feil)])


def test_like_id_stopper_innlesingen():
    with pytest.raises(PlaybookFeil):
        valider([_regel(), _regel()])


def test_playbookbrudd_skilles_fra_lovbrudd():
    regler = valider([_regel(betingelse={"felt": "sats_promille", "operator": ">=", "verdi": 1.5})])
    v = Kildekontroll(Jev(), _ledd, playbookregler=regler)
    fakta = {"klausul_id": "01JF3K0000000000000000000A/4.2", "begrep": "kj:Dagmulkt", "sitat": "…"}
    brudd = v.sjekk_regler({**fakta, "sats_promille": 0.5}, "kj:Dagmulkt")
    assert [b.regel_id for b in lovbrudd(brudd)] == ["R-DM-01"]
    assert [b.regel_id for b in playbookbrudd(brudd)] == ["P-XX-01"]
    # Holder loven, men ikke byråets strengere krav:
    brudd = v.sjekk_regler({**fakta, "sats_promille": 1.2}, "kj:Dagmulkt")
    assert [b.regel_id for b in brudd] == ["P-XX-01"]
    # Manglende felt gir ingen brudd:
    assert v.sjekk_regler(fakta, "kj:Dagmulkt") == []


def test_enumfelt_godtar_gyldig_verdi_og_avviser_ukjent():
    ok = {"felt": "grunnlag", "operator": "==", "verdi": "samla_vederlag"}
    assert valider([_regel(betingelse=ok)])
    with pytest.raises(PlaybookFeil):
        valider([_regel(betingelse={**ok, "verdi": "halve_vederlaget"})])


def test_standardplaybooken_brukes_av_lag_verifier():
    fakta = {"klausul_id": "01JF3K0000000000000000000A/4.2", "begrep": "kj:Avbestilling", "sitat": "…",
             "gebyr_prosent": 5.0}
    assert [b.regel_id for b in lag_verifier(Jev(), _ledd).sjekk_regler(fakta, "kj:Avbestilling")] == ["P-AV-01"]
