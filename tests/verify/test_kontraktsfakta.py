"""Kildekontrollen av Kontraktsfakta (docs/kontraktsendringer/004, «Kildekontroll»)."""
from schema.python.kontrakt import Feltsitat, Kontraktsfakta, Omfang
from verify import kontroller_kontraktsfakta

KID = "01M966VTMRM72QCH9NYJPA77FD"
TEKST = [
    "| Samlet vederlag før eventuelle endringer | 6 500 000 kr |",
    "Garantien utgjør 3 % av det samlede vederlaget. Med vederlaget i punkt 6.1 er garantibeløpet 195 000 kr.",
    "Byggevederlaget på 5 100 000 kr faktureres samlet.",
    "| Fastpris ekskl. merverdiavgift | 168 000 kr |",
    "På avtaledatoen er 1 G 136 549 kr og 2 G 273 098 kr.",
    "Tomtekjøpet og byggekontrakten utgjør til sammen én avtale om rett til fast eiendom med ny bolig.",
    "Oppdraget gjelder utskifting av taktekking og etterisolering av eksisterende enebolig.",
]
KONTRAKT = {"id": KID, "klausuler": [{"tekst": t} for t in TEKST]}


def _fakta(vederlag=None, sitat=None, **kw):
    sitater = [Feltsitat(felt="vederlag_kr", tekst=sitat)] if sitat else []
    return Kontraktsfakta(kontrakt_id=KID, vederlag_kr=vederlag, omfang=kw.pop("omfang", Omfang.innenfor),
                          sitater=sitater + kw.pop("sitater", []), **kw)


def test_vederlag_bundet_til_totalen_godtas():
    ut = kontroller_kontraktsfakta(_fakta(6_500_000, "Samlet vederlag før eventuelle endringer | 6 500 000 kr"), KONTRAKT)
    assert ut.vederlag_kr == 6_500_000


def test_delbelop_og_andre_belop_avvises():
    for verdi, sitat in [(195_000, "Med vederlaget i punkt 6.1 er garantibeløpet 195 000 kr"),
                         (5_100_000, "Byggevederlaget på 5 100 000 kr faktureres samlet."),
                         (168_000, "Fastpris ekskl. merverdiavgift | 168 000 kr"),
                         (273_098, "2 G 273 098 kr"),
                         (6_500_000, "Samlet vederlag er 6 500 000 kr"),  # ikke ordrett
                         (6_400_000, "Samlet vederlag før eventuelle endringer | 6 500 000 kr")]:
        assert kontroller_kontraktsfakta(_fakta(verdi, sitat), KONTRAKT).vederlag_kr is None, sitat


def test_rett_til_grunn_krever_ordrett_sitat():
    med = _fakta(omfatter_rett_til_grunn=True,
                 sitater=[Feltsitat(felt="omfatter_rett_til_grunn", tekst="utgjør til sammen én avtale om rett til fast eiendom")])
    uten = _fakta(omfatter_rett_til_grunn=True, sitater=[Feltsitat(felt="omfatter_rett_til_grunn", tekst="tomt inkludert")])
    assert kontroller_kontraktsfakta(med, KONTRAKT).omfatter_rett_til_grunn is True
    assert kontroller_kontraktsfakta(uten, KONTRAKT).omfatter_rett_til_grunn is None


def test_utenfor_uten_sitat_blir_uavklart():
    med = _fakta(omfang=Omfang.utenfor, sitater=[Feltsitat(felt="omfang", tekst="etterisolering av eksisterende enebolig")])
    uten = _fakta(omfang=Omfang.utenfor)
    assert kontroller_kontraktsfakta(med, KONTRAKT).omfang == Omfang.utenfor
    assert kontroller_kontraktsfakta(uten, KONTRAKT).omfang == Omfang.uavklart
