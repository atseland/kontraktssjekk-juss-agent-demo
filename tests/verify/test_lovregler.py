"""Lovreglene i verify/: ett faktum som bryter, ett som holder, og ett der faktum mangler.

Testfaktaene er laget fra lovteksten (buofl §§ 9, 12, 15, 18, 30, 47), ikke fra testkontrakter.
"""
import pytest

from verify import LOVREGLER, sjekk_lovregler
from verify.konstanter import GRUNNBELOP

KLAUSUL = "01JF3K0000000000000000000A/4.2"
STORT = 5_000_000           # vederlag over 2 G
LITE = 2 * GRUNNBELOP.kr    # ikke over 2 G: garanti kreves ikke (§ 12 (1))


def fakta(begrep, **felt):
    return {"klausul_id": KLAUSUL, "begrep": begrep, "sitat": "…", **felt}


def regel_ids(begrep, **felt):
    return [b.regel_id for b in sjekk_lovregler(fakta(begrep, **felt), begrep)]


# (regel, begrep, brudd, holder, mangler)
TILFELLER = [
    ("R-DM-01", "kj:Dagmulkt", {"sats_promille": 0.5}, {"sats_promille": 1.0}, {}),
    ("R-DM-01", "kj:Dagmulkt", {"sats_promille": 0.9, "omfatter_rett_til_grunn": False},
     {"sats_promille": 0.75, "omfatter_rett_til_grunn": True}, {"omfatter_rett_til_grunn": False}),
    ("R-DM-02", "kj:Dagmulkt", {"sats_promille": 1.0, "grunnlag": "del_av_vederlag", "omfatter_rett_til_grunn": False},
     {"sats_promille": 1.0, "grunnlag": "samla_vederlag", "omfatter_rett_til_grunn": False},
     {"grunnlag": "del_av_vederlag"}),
    ("R-DM-03", "kj:Dagmulkt", {"fast_belop_kr": 500.0}, {"fast_belop_kr": 1000.0}, {}),
    # Satsen av samla vederlag gir beløpet per dag når vederlaget er kjent.
    ("R-DM-03", "kj:Dagmulkt", {"sats_promille": 1.0, "grunnlag": "samla_vederlag", "vederlag_kr": 200_000},
     {"sats_promille": 1.0, "grunnlag": "samla_vederlag", "vederlag_kr": 1_000_000},
     {"sats_promille": 1.0, "grunnlag": "samla_vederlag"}),
    ("R-DM-04", "kj:Dagmulkt", {"fast_belop_kr": 3000.0, "vederlag_kr": 5_000_000},
     {"fast_belop_kr": 5000.0, "vederlag_kr": 5_000_000}, {"fast_belop_kr": 3000.0}),
    ("R-DM-05", "kj:Dagmulkt", {"maks_dager": 60}, {"maks_dager": 100}, {}),
    ("R-GA-01", "kj:Garanti", {"prosent_for_overtakelse": 5, "vederlag_kr": STORT, "omfatter_rett_til_grunn": False},
     {"prosent_for_overtakelse": 10, "vederlag_kr": STORT}, {"vederlag_kr": STORT}),
    ("R-GA-02", "kj:Garanti", {"prosent_etter_overtakelse": 3, "vederlag_kr": STORT},
     {"prosent_etter_overtakelse": 5, "vederlag_kr": STORT}, {"vederlag_kr": STORT}),
    ("R-GA-03", "kj:Garanti", {"ar_etter_overtakelse": 3, "vederlag_kr": STORT},
     {"ar_etter_overtakelse": 5, "vederlag_kr": STORT}, {"vederlag_kr": STORT}),
    ("R-FO-01", "kj:Forskudd", {"prosent_etter_overtakelse": 5}, {"prosent_etter_overtakelse": 10}, {}),
    ("R-OT-01", "kj:Overtakelse", {"varsel_dager": 3}, {"varsel_dager": 7}, {}),
    ("R-MA-01", "kj:Mangel", {"reklamasjonsfrist_ar": 3}, {"reklamasjonsfrist_ar": 5}, {}),
    ("R-TH-01", "kj:Tilbakehold", {"maks_tilbakehold_kr": 20_000.0}, {"tilbakehold_forbudt": False}, {}),
    ("R-EN-01", "kj:Endring", {"grense_prosent": 10}, {"grense_prosent": 15}, {}),
]


@pytest.mark.parametrize("regel,begrep,brudd,holder,mangler", TILFELLER,
                         ids=[f"{t[0]}-{i}" for i, t in enumerate(TILFELLER)])
def test_regel(regel, begrep, brudd, holder, mangler):
    assert regel in regel_ids(begrep, **brudd)
    assert regel not in regel_ids(begrep, **holder)
    assert regel not in regel_ids(begrep, **mangler)


def test_alle_lovregler_er_testet():
    assert {r.id for r in LOVREGLER} == {t[0] for t in TILFELLER}


def test_regelbrudd_har_sporbare_felt():
    (b,) = sjekk_lovregler(fakta("kj:Dagmulkt", sats_promille=0.5), "kj:Dagmulkt")
    assert (b.regel_id, b.felt, b.verdi, b.ledd_id) == ("R-DM-01", "sats_promille", 0.5, "LOV-1997-06-13-43/§18/2")
    assert "1 promille" in b.krav


# ---- uavgjorte mellomrom: ukjent unntak gir ikke brudd ---------------------------------

def test_dagmulkt_mellom_075_og_1_uten_kjent_grunn_er_uavgjort():
    assert regel_ids("kj:Dagmulkt", sats_promille=0.8) == []


def test_dagmulkt_mellom_075_og_1_med_rett_til_grunn_holder():
    assert regel_ids("kj:Dagmulkt", sats_promille=0.8, omfatter_rett_til_grunn=True) == []


def test_dagmulkt_av_del_med_hoyere_sats_er_uavgjort():
    assert regel_ids("kj:Dagmulkt", sats_promille=1.5, grunnlag="del_av_vederlag") == []


def test_dagmulkt_av_del_med_ukjent_grunn_og_sats_1_er_uavgjort():
    assert regel_ids("kj:Dagmulkt", sats_promille=1.0, grunnlag="del_av_vederlag") == []


def test_garanti_uten_kjent_vederlag_gir_ikke_brudd():
    assert regel_ids("kj:Garanti", prosent_for_overtakelse=1, prosent_etter_overtakelse=1,
                     ar_etter_overtakelse=1) == []


def test_garanti_kreves_ikke_ved_vederlag_til_og_med_2g():
    assert regel_ids("kj:Garanti", prosent_for_overtakelse=1, vederlag_kr=LITE) == []
    assert regel_ids("kj:Garanti", prosent_for_overtakelse=1, vederlag_kr=LITE + 1) == ["R-GA-01"]


def test_garanti_med_rett_til_grunn_holder_med_3_prosent_for_overtakelse():
    assert regel_ids("kj:Garanti", prosent_for_overtakelse=3, vederlag_kr=STORT,
                     omfatter_rett_til_grunn=True) == []
    (b,) = sjekk_lovregler(fakta("kj:Garanti", prosent_for_overtakelse=2, vederlag_kr=STORT,
                                 omfatter_rett_til_grunn=True), "kj:Garanti")
    assert b.ledd_id == "LOV-1997-06-13-43/§12/4"


def test_garanti_mellom_3_og_10_uten_kjent_grunn_er_uavgjort():
    assert regel_ids("kj:Garanti", prosent_for_overtakelse=5, vederlag_kr=STORT) == []


def test_lengre_dagmulkttak_og_reklamasjonsfrist_er_bedre_for_forbrukeren():
    assert regel_ids("kj:Dagmulkt", maks_dager=200) == []
    assert regel_ids("kj:Mangel", reklamasjonsfrist_ar=10) == []


def test_begrep_uten_lovregler_gir_ingen_brudd():
    assert regel_ids("kj:Prisoverslag", maks_overskridelse_prosent=50) == []


def test_fakta_som_objekt_virker():
    from schema.python.fakta import DagmulktFakta
    f = DagmulktFakta(klausul_id=KLAUSUL, begrep="kj:Dagmulkt", sitat="…", maks_dager=30)
    assert [b.regel_id for b in sjekk_lovregler(f, "kj:Dagmulkt")] == ["R-DM-05"]
