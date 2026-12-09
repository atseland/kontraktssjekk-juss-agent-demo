"""Lovregler (R-…) og maskinelle playbookregler (P-…) mot faktaene fra en klausul.

Lovreglene er de ufravikelige tallgrensene i bustadoppføringslova (buofl § 3) som
Fakta-klassene i ontologien kan uttrykke. Hver regel er skrevet som «dårligere for
forbrukeren enn loven», ikke som en kopi av tallet i loven.

Prinsipp for manglende fakta: en regel gir bare brudd når verdien er et brudd uansett
hva de manglende faktaene er. Eksempel: er det ukjent om avtalen omfatter rett til
grunn, brukes den laveste grensen loven har (0,75 promille i § 18). Er vederlaget ukjent,
kan unntaket for vederlag under 2 G i § 12 ikke utelukkes, så garantireglene er tause.
Et falskt lovbrudd er dyrt: review/ hopper da over vurderingen i Jev (rutingsregel 1).
"""
from __future__ import annotations

import operator
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from schema.python import fakta as F
from schema.python.kontrakt import Playbookregel, Regelbrudd

from .konstanter import BUOFL, GRUNNBELOP

Les = Callable[[str], Any]


def _ledd(paragraf: int, ledd: int) -> str:
    return f"{BUOFL}/§{paragraf}/{ledd}"


def _verdi(v):
    return getattr(v, "value", v)


def leser(fakta) -> Les:
    """Felt fra Fakta-objekt eller dict. Enum gir verdien sin, ukjent felt gir None."""
    if isinstance(fakta, dict):
        return lambda navn: _verdi(fakta.get(navn))
    return lambda navn: _verdi(getattr(fakta, navn, None))


@dataclass(frozen=True)
class Treff:
    """Et sikkert brudd. Kan overstyre ledd og krav når de avhenger av faktaene."""
    ledd_id: str | None = None
    krav: str | None = None


@dataclass(frozen=True)
class Lovregel:
    id: str
    begrep: str
    felt: str
    ledd_id: str
    krav: str
    sjekk: Callable[[Les], Treff | None]


# ---- hjelpere for unntak i loven -----------------------------------------------------

def _min_dagmulkt_promille(f: Les) -> float:
    """§ 18 (2): 1 promille, 0,75 når avtalen omfatter rett til grunn. Ukjent: 0,75."""
    return 1.0 if f("omfatter_rett_til_grunn") is False else 0.75


def _garanti_kreves(f: Les) -> bool | None:
    """§ 12 (1): garanti kreves bare når vederlaget overstiger 2 G. Ukjent vederlag: None."""
    vederlag = f("vederlag_kr")
    if vederlag is None:
        return None
    return vederlag > 2 * GRUNNBELOP.kr


def _garantiledd(f: Les) -> str:
    return _ledd(12, 4) if f("omfatter_rett_til_grunn") is True else _ledd(12, 3)


def _under(felt: str, grense: float) -> Callable[[Les], Treff | None]:
    def sjekk(f: Les):
        v = f(felt)
        return Treff() if v is not None and v < grense else None
    return sjekk


def _satt(felt: str) -> Callable[[Les], Treff | None]:
    """Brudd når feltet har en verdi i det hele tatt (loven tillater ingen slik grense)."""
    return lambda f: Treff() if f(felt) is not None else None


# ---- dagmulkt, § 18 (2) ----------------------------------------------------------------

def _dm_sats(f: Les):
    s = f("sats_promille")
    if s is None or s >= _min_dagmulkt_promille(f):
        return None
    return Treff()


def _dm_del_av_vederlag(f: Les):
    # Mulkt av en del av vederlaget med akkurat lovens minstesats er alltid under
    # minstesatsen av det samla vederlaget. Lavere sats fanges av R-DM-01, høyere er uavgjort.
    s = f("sats_promille")
    if f("grunnlag") != "del_av_vederlag" or s is None:
        return None
    return Treff() if abs(s - _min_dagmulkt_promille(f)) < 1e-9 else None


def _dm_fast_under_g(f: Les):
    # Beløpet per dag er enten oppgitt i kroner, eller satsen av det samla vederlaget når begge er kjent.
    b = f("fast_belop_kr")
    if b is None and f("grunnlag") == "samla_vederlag" and f("sats_promille") is not None and f("vederlag_kr"):
        b = f("sats_promille") / 1000 * f("vederlag_kr")
    return Treff() if b is not None and b < 0.005 * GRUNNBELOP.kr else None


def _dm_fast_under_sats(f: Les):
    b, vederlag = f("fast_belop_kr"), f("vederlag_kr")
    if b is None or vederlag is None:
        return None
    minst = _min_dagmulkt_promille(f) / 1000 * vederlag
    if b < minst:
        return Treff(krav=f"Dagmulkt per dag minst {_min_dagmulkt_promille(f):g} promille av samla vederlag "
                          f"({minst:,.0f} kr ved vederlag {vederlag:,.0f} kr)".replace(",", " "))
    return None


# ---- garanti, § 12 ---------------------------------------------------------------------

def _ga_for(f: Les):
    if not _garanti_kreves(f):
        return None
    p = f("prosent_for_overtakelse")
    grunn = f("omfatter_rett_til_grunn")
    minst = 10.0 if grunn is False else 3.0
    if p is None or p >= minst:
        return None
    if grunn is None:   # under 3 % er brudd i begge tilfeller; hovedregelen siteres
        return Treff(ledd_id=_ledd(12, 3))
    return Treff(ledd_id=_garantiledd(f), krav=f"Garanti før og ved overtakelse minst {minst:g} % av vederlaget")


def _ga_etter(f: Les):
    if not _garanti_kreves(f):
        return None
    p = f("prosent_etter_overtakelse")
    return Treff(ledd_id=_garantiledd(f)) if p is not None and p < 5 else None


def _ga_ar(f: Les):
    if not _garanti_kreves(f):
        return None
    a = f("ar_etter_overtakelse")
    return Treff(ledd_id=_garantiledd(f)) if a is not None and a < 5 else None


_G = f"G = {GRUNNBELOP.kr:,.0f} kr fra {GRUNNBELOP.gjelder_fra}".replace(",", " ")

LOVREGLER: tuple[Lovregel, ...] = (
    Lovregel("R-DM-01", "kj:Dagmulkt", "sats_promille", _ledd(18, 2),
             "Dagmulkt minst 1 promille av samla vederlag per dag (0,75 promille når avtalen "
             "omfatter rett til grunn)", _dm_sats),
    Lovregel("R-DM-02", "kj:Dagmulkt", "grunnlag", _ledd(18, 2),
             "Dagmulkt med lovens minstesats skal regnes av det samla vederlaget, ikke av en del av det",
             _dm_del_av_vederlag),
    Lovregel("R-DM-03", "kj:Dagmulkt", "fast_belop_kr", _ledd(18, 2),
             f"Dagmulkt per dag minst en halv prosent av grunnbeløpet ({0.005 * GRUNNBELOP.kr:.2f} kr, {_G})",
             _dm_fast_under_g),
    Lovregel("R-DM-04", "kj:Dagmulkt", "fast_belop_kr", _ledd(18, 2),
             "Dagmulkt per dag minst 1 promille av samla vederlag (0,75 promille ved rett til grunn)",
             _dm_fast_under_sats),
    Lovregel("R-DM-05", "kj:Dagmulkt", "maks_dager", _ledd(18, 2),
             "Dagmulkt kan kreves i minst 100 dager; et lavere tak er dårligere for forbrukeren",
             _under("maks_dager", 100)),
    Lovregel("R-GA-01", "kj:Garanti", "prosent_for_overtakelse", _ledd(12, 3),
             "Garanti før og ved overtakelse minst 10 % av vederlaget (3 % når avtalen omfatter rett "
             f"til grunn). Gjelder når vederlaget overstiger 2 G ({_G})", _ga_for),
    Lovregel("R-GA-02", "kj:Garanti", "prosent_etter_overtakelse", _ledd(12, 3),
             f"Garanti etter overtakelse minst 5 % av vederlaget. Gjelder når vederlaget overstiger 2 G ({_G})",
             _ga_etter),
    Lovregel("R-GA-03", "kj:Garanti", "ar_etter_overtakelse", _ledd(12, 3),
             f"Garantien skal gjelde minst fem år etter overtakelsen. Gjelder når vederlaget overstiger 2 G ({_G})",
             _ga_ar),
    Lovregel("R-FO-01", "kj:Forskudd", "prosent_etter_overtakelse", _ledd(47, 1),
             "Minst en tiendedel (10 %) av vederlaget skal ikke betales før overtakelsen",
             _under("prosent_etter_overtakelse", 10)),
    Lovregel("R-OT-01", "kj:Overtakelse", "varsel_dager", _ledd(15, 1),
             "Innkalling til overtakelsesforretning med minst sju dagers varsel",
             _under("varsel_dager", 7)),
    Lovregel("R-MA-01", "kj:Mangel", "reklamasjonsfrist_ar", _ledd(30, 1),
             "Absolutt reklamasjonsfrist kan ikke være kortere enn fem år etter overtakelsen",
             _under("reklamasjonsfrist_ar", 5)),
    Lovregel("R-TH-01", "kj:Tilbakehold", "maks_tilbakehold_kr", _ledd(31, 1),
             "Forbrukeren kan holde tilbake så mye av vederlaget som er nødvendig for å sikre kravet; "
             "et fast tak i kroner er dårligere for forbrukeren", _satt("maks_tilbakehold_kr")),
    Lovregel("R-EN-01", "kj:Endring", "grense_prosent", _ledd(9, 3),
             "Retten til å kreve endringer kan bare avtales bort for endringer som endrer vederlaget "
             "med 15 % eller mer", _under("grense_prosent", 15)),
)


def _valider(fakta, begrep: str):
    """Dict valideres mot Fakta-klassen for begrepet, så tall og enum får riktig type."""
    if isinstance(fakta, dict):
        klasse = getattr(F, begrep.removeprefix("kj:") + "Fakta", None)
        if isinstance(klasse, type) and issubclass(klasse, F.Fakta):
            return klasse.model_validate(fakta)
    return fakta


def sjekk_lovregler(fakta, begrep: str) -> list[Regelbrudd]:
    f = leser(_valider(fakta, begrep))
    brudd = []
    for r in LOVREGLER:
        if r.begrep != begrep:
            continue
        treff = r.sjekk(f)
        if treff is not None:
            brudd.append(Regelbrudd(regel_id=r.id, begrep=begrep, felt=r.felt, verdi=f(r.felt),
                                    krav=treff.krav or r.krav, ledd_id=treff.ledd_id or r.ledd_id))
    return brudd


_OPERATORER = {"<": operator.lt, "<=": operator.le, "==": operator.eq,
               ">=": operator.ge, ">": operator.gt, "!=": operator.ne}


def sjekk_playbook(fakta, begrep: str, regler: Iterable[Playbookregel]) -> list[Regelbrudd]:
    """Maskinelle playbookregler. Betingelsen sier hva som skal holde; manglende felt gir ikke brudd."""
    f = leser(_valider(fakta, begrep))
    brudd = []
    for r in regler:
        if r.begrep != begrep or r.betingelse is None:
            continue
        b = r.betingelse
        v = f(b.felt)
        if v is None:
            continue
        if not _OPERATORER[b.operator](v, b.verdi):
            brudd.append(Regelbrudd(regel_id=r.id, begrep=begrep, felt=b.felt, verdi=v,
                                    krav=f"{r.beskrivelse} ({b.felt} {b.operator} {b.verdi})",
                                    ledd_id=r.forankret_i))
    return brudd


def lovbrudd(brudd: Iterable[Regelbrudd]) -> list[Regelbrudd]:
    """Brudd på lovregler (R-…). review/ gir dem STRIDER_MOT_LOV."""
    return [b for b in brudd if b.regel_id.startswith("R-")]


def playbookbrudd(brudd: Iterable[Regelbrudd]) -> list[Regelbrudd]:
    """Brudd på byråets playbook (P-…). review/ gir dem AVVIK_PLAYBOOK."""
    return [b for b in brudd if b.regel_id.startswith("P-")]
