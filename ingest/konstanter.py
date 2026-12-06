"""Tallene i loven som reglene i verify/ sjekker mot (tabellen konstant).

Håndlaget, ikke regex: loven skriver ofte tallene med ord («ti prosent», «fem år»).
Hver konstant har et `belegg`, et ordrett utdrag av leddet. Lastingen stopper hvis leddet
ikke finnes eller ikke inneholder belegget, så en lovendring ikke gir stille feil.
ID-er: LOV.<lov_kort><paragraf>.<navn> (docs/kontrakter.md §6: «LOV.buofl18.sats»).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

BUOFL = "LOV-1997-06-13-43"
AVHL = "LOV-1992-07-03-93"


@dataclass(frozen=True)
class Konstant:
    id: str
    verdi: Decimal
    enhet: str
    ledd_id: str
    belegg: str
    beskrivelse: str


def _k(id_, verdi, enhet, ledd_id, belegg, beskrivelse):
    return Konstant(id_, Decimal(str(verdi)), enhet, ledd_id, belegg, beskrivelse)


KONSTANTER: list[Konstant] = [
    _k("LOV.buofl18.sats", 1, "promille_per_dag", f"{BUOFL}/§18/2", "skal dagmulkta vere 1 promille av det samla vederlaget",
       "Dagmulkt per dag når ikke høyere mulkt er avtalt"),
    _k("LOV.buofl18.sats_med_grunn", 0.75, "promille_per_dag", f"{BUOFL}/§18/2", "skal lågaste sats likevel vere 0,75 promille",
       "Laveste dagmulktsats når avtalen omfatter eiendomsrett til grunnen"),
    _k("LOV.buofl18.minstebelop", 0.5, "prosent_av_G", f"{BUOFL}/§18/2",
       "ikkje i noko tilfelle vere mindre enn ein halv prosent av grunnsummen", "Dagmulkt per dag er minst 0,5 % av G"),
    _k("LOV.buofl18.maks_dager", 100, "dager", f"{BUOFL}/§18/2", "Dagmulkt kan ikkje krevjast for meir enn 100 dagar",
       "Dagmulkt løper i høyst 100 dager"),
    _k("LOV.buofl12.garantiplikt_grense", 2, "G", f"{BUOFL}/§12/1", "ikkje vil overstige to gonger grunnsummen",
       "Ingen garantiplikt når vederlaget ikke overstiger 2 G"),
    _k("LOV.buofl12.garanti", 10, "prosent_av_vederlag", f"{BUOFL}/§12/3", "minst svarer til ti prosent av vederlaget",
       "Garanti minst 10 % av vederlaget"),
    _k("LOV.buofl12.garanti_etter_overtakelse", 5, "prosent_av_vederlag", f"{BUOFL}/§12/3",
       "kan garantisummen likevel vere fem prosent av vederlaget", "Garanti for krav etter overtakelsen kan være 5 %"),
    _k("LOV.buofl12.garanti_ar", 5, "ar_etter_overtakelse", f"{BUOFL}/§12/3", "Garantien skal gjelde fram til fem år etter overtakinga",
       "Garantien gjelder til 5 år etter overtakelsen"),
    _k("LOV.buofl12.garanti_med_grunn", 5, "prosent_av_vederlag", f"{BUOFL}/§12/4",
       "minst svarer til fem prosent av vederlaget", "Garanti minst 5 % når avtalen omfatter rett til grunn"),
    _k("LOV.buofl12.garanti_med_grunn_for_overtakelse", 3, "prosent_av_vederlag", f"{BUOFL}/§12/4",
       "kan garantisummen likevel vere tre prosent av vederlaget",
       "Garanti for krav før overtakelsen kan være 3 % når avtalen omfatter rett til grunn"),
    _k("LOV.buofl9.endring_grense", 15, "prosent_av_vederlag", f"{BUOFL}/§9/3", "endre vederlaget med 15 prosent eller meir",
       "Kan avtale at forbrukeren ikke kan kreve endringer som endrer vederlaget med 15 % eller mer"),
    _k("LOV.buofl15.varsel", 7, "dager", f"{BUOFL}/§15/1", "med minst sju dagars varsel",
       "Innkalling til overtakelsesforretning med minst 7 dagers varsel"),
    _k("LOV.buofl30.reklamasjon_ar", 5, "ar_etter_overtakelse", f"{BUOFL}/§30/1", "seinare enn fem år etter overtakinga",
       "Absolutt reklamasjonsfrist 5 år etter overtakelsen"),
    _k("LOV.buofl41.prisoverslag", 15, "prosent_over_overslag", f"{BUOFL}/§41/3", "og høgst med 15 prosent",
       "Vederlaget kan overstige prisoverslaget med høyst 15 %"),
    _k("LOV.buofl47.etter_overtakelse", 10, "prosent_av_vederlag", f"{BUOFL}/§47/1",
       "minst ein tiandedel av vederlaget ikkje skal betalast før overtakinga",
       "Minst 10 % av vederlaget forfaller først ved overtakelsen"),
    _k("LOV.avhl4-19.reklamasjon_ar", 5, "ar_etter_overtakelse", f"{AVHL}/§4-19/2", "seinast skje 5 år etter",
       "Absolutt reklamasjonsfrist 5 år etter at kjøperen overtok bruken"),
]


def kontroller(tekst_for: dict[str, str]) -> None:
    """Stopper hvis en konstant peker på et ledd som mangler eller ikke har belegget."""
    feil = []
    for k in KONSTANTER:
        if k.ledd_id not in tekst_for:
            feil.append(f"{k.id}: leddet {k.ledd_id} finnes ikke")
        elif k.belegg not in tekst_for[k.ledd_id]:
            feil.append(f"{k.id}: {k.ledd_id} inneholder ikke «{k.belegg}»")
    if feil:
        raise ValueError("Konstantene stemmer ikke med lovteksten:\n  " + "\n  ".join(feil))
