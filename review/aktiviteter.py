"""Aktivitetene i contracts/temporal.yaml. Hver gjør ett kall mot en domenemodul.

Felles for alle (se `_aktivitet`):
  1. Skriv Kjoring-tilstanden fra workflowen til kjoring-tabellen.
  2. Finnes (kjoring_id, steg, nokkel) i steg_resultat, returneres det lagrede svaret (idempotens).
  3. Ellers kjøres steget, og resultatet skrives til steg_resultat før det returneres.
Til workflowen går bare et lite sammendrag (`svar`) med kostnad_usd. Fullt resultat (`data`) blir i
steg_resultat, der senere steg leser det.

Domenemodulene importeres inne i funksjonene, så `import review` er lett i workflow-sandkassen.
"""
from __future__ import annotations

import logging
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError

from review.avhengigheter import Avhengigheter, hent_avhengigheter
from review.modeller import Steg
from review.valg import idempotensnokkel

log = logging.getLogger(__name__)


def _rot() -> Path:
    """Roten av repoet. En funksjon, ikke en konstant: modulen importeres også i workflow-sandkassen."""
    return Path(__file__).resolve().parents[1]

SCHEMA_HOVEDVERSJON = "1"          # contracts/schema.linkml.yaml version 1.x
MAKS_BEGREPER_PER_KLAUSUL = 3      # klassifiser gir ofte mange; de sikreste først
MIN_EGEN_TEKST = 15                # kortere egen tekst enn dette er overskrift eller rest («Se vedlegg.»); «Dagmulkt betales i 5 dager.» skal med
FUNNTYPE = {"STRIDER_MOT_LOV": "strid", "AVVIK_PLAYBOOK": "avvik", "KAN_IKKE_AVGJORES": "avvik"}


@dataclass
class Resultat:
    svar: dict
    data: Any = None
    funn: list[dict] | None = None
    erstatt_klausul: tuple[str | None] | None = None
    lagre: bool = True


def _aktivitet(navn: str):
    def dekor(fn: Callable[[Avhengigheter, Steg], Resultat]):
        @activity.defn(name=navn)
        def kjor(steg: Steg) -> dict:
            avh = hent_avhengigheter()
            if steg.tilstand:
                avh.lager.oppdater_kjoring(steg.tilstand)
            if steg.data.get("vurderinger"):
                avh.lager.sett_funnstatus(steg.data["vurderinger"])
            nokkel = idempotensnokkel(navn, steg.klausul_id, steg.begrep)
            if (lagret := avh.lager.hent_steg(steg.kjoring_id, navn, nokkel)) is not None:
                return lagret["svar"]
            r = fn(avh, steg)
            r.svar.setdefault("kostnad_usd", 0.0)
            if r.lagre:
                avh.lager.lagre_steg(steg.kjoring_id, navn, nokkel, {"svar": r.svar, "data": r.data},
                                     funn=r.funn, erstatt_klausul=r.erstatt_klausul)
            return r.svar

        kjor.__name__ = kjor.__qualname__ = navn
        kjor.__doc__ = fn.__doc__
        return kjor
    return dekor


# --- oppslag i steg_resultat ------------------------------------------------------------

_KONTRAKTER: OrderedDict[str, Any] = OrderedDict()
_KONTRAKT_LAS = Lock()


def _data(avh: Avhengigheter, kjoring_id: str, steg: str, klausul_id: str | None = None,
          begrep: str | None = None) -> Any:
    p = avh.lager.hent_steg(kjoring_id, steg, idempotensnokkel(steg, klausul_id, begrep))
    if p is None:
        raise ApplicationError(f"{steg} mangler i steg_resultat for {kjoring_id} {klausul_id or ''}",
                               type="ManglerSteg")
    return p["data"]


def _kontrakt(avh: Avhengigheter, kjoring_id: str):
    from review.typer import Kontrakt

    with _KONTRAKT_LAS:
        if kjoring_id in _KONTRAKTER:
            _KONTRAKTER.move_to_end(kjoring_id)
            return _KONTRAKTER[kjoring_id]
    k = Kontrakt.model_validate(_data(avh, kjoring_id, "parse_kontrakt"))
    with _KONTRAKT_LAS:
        _KONTRAKTER[kjoring_id] = k
        while len(_KONTRAKTER) > 16:
            _KONTRAKTER.popitem(last=False)
    return k


def _klausul(avh: Avhengigheter, steg: Steg):
    for k in _kontrakt(avh, steg.kjoring_id).klausuler or []:
        if k.id == steg.klausul_id:
            return k
    raise ApplicationError(f"Fant ikke klausul {steg.klausul_id}", type="UgyldigInndata", non_retryable=True)


def _kandidater(avh: Avhengigheter, steg: Steg) -> list:
    from review.typer import Kandidat

    return [Kandidat.model_validate(k) for k in _data(avh, steg.kjoring_id, "finn_kandidater", steg.klausul_id)]


def _ledd_oppslag(avh: Avhengigheter, kandidater: list) -> Callable[[str], Any]:
    """ledd(ledd_id) -> Ledd: først blant kandidatene, så i lagret (Postgres). LookupError hvis ukjent."""
    from review.typer import Ledd

    kjente = {k.ledd.id: k.ledd for k in kandidater}

    def ledd(ledd_id: str):
        if ledd_id in kjente:
            return kjente[ledd_id]
        rad = avh.lager.hent_ledd(ledd_id)
        if rad is None:
            raise LookupError(ledd_id)
        kjente[ledd_id] = Ledd.model_validate(rad)
        return kjente[ledd_id]
    return ledd


def _valgte_ledd(avh: Avhengigheter, steg: Steg, kandidater: list) -> list:
    valgt = _data(avh, steg.kjoring_id, "velg_ledd", steg.klausul_id)["ledd_ider"]
    etter_id = {k.ledd.id: k.ledd for k in kandidater}
    return [etter_id[i] for i in valgt if i in etter_id]


def _regelbrudd(avh: Avhengigheter, steg: Steg) -> list:
    """Alle regelbrudd for klausulen, fra sjekk_regler for hvert begrep som hadde fakta."""
    from review.typer import Regelbrudd

    ut = []
    for b in _data(avh, steg.kjoring_id, "klassifiser", steg.klausul_id)["begreper"]:
        p = avh.lager.hent_steg(steg.kjoring_id, "sjekk_regler", idempotensnokkel("sjekk_regler", steg.klausul_id, b))
        if p is not None:
            ut.extend(Regelbrudd.model_validate(r) for r in p["data"])
    return ut


def _fil(fil_ref: str) -> Path:
    """fil_ref er en sti på disk; relative stier gjelder fra roten av repoet (.data/filer/…)."""
    sti = Path(fil_ref)
    return sti if sti.is_absolute() else _rot() / sti


def _verdi(v: Any) -> Any:
    return getattr(v, "value", v)


def _dump(obj: Any) -> Any:
    return obj.model_dump(mode="json", exclude_none=True) if hasattr(obj, "model_dump") else obj


# --- aktivitetene -------------------------------------------------------------------------

@_aktivitet("parse_kontrakt")
def parse_kontrakt(avh: Avhengigheter, steg: Steg) -> Resultat:
    """fil_ref → Kontrakt. Lagrer kontrakt og klausuler, og sier hvilke klausuler som skal analyseres."""
    versjon = str(steg.data.get("schema_versjon") or "")
    if versjon.split(".")[0] != SCHEMA_HOVEDVERSJON:
        raise ApplicationError(f"Ukjent schema_versjon {versjon!r}; review støtter {SCHEMA_HOVEDVERSJON}.x",
                               type="UgyldigInndata", non_retryable=True)
    sti = _fil(steg.data["fil_ref"])
    if not sti.is_file():
        raise ApplicationError(f"Fant ikke fila {sti}", type="UgyldigInndata", non_retryable=True)
    kontrakt = med_kontrakt_id(avh.parser.parse(sti.read_bytes(), sti.name), steg.kjoring_id)
    data = _dump(kontrakt)
    avh.lager.lagre_kontrakt(data)
    klausuler = [{"id": k.id, "nummer": k.nummer, "analyser": skal_analyseres(k)} for k in kontrakt.klausuler or []]
    return Resultat({"kontrakt_id": kontrakt.id, "klausuler": klausuler, "budsjett_usd": avh.budsjett_usd}, data)


def med_kontrakt_id(kontrakt: Any, ny_id: str) -> Any:
    """Kontrakten får kjøringens ID (én kontrakt per kjøring). Da har Kjoring.kontrakt_id en gyldig
    verdi fra første øyeblikk, også før parsingen er ferdig eller når den feiler. KlausulId følger med."""
    gammel = kontrakt.id
    klausuler = [k.model_copy(update={"id": ny_id + k.id[len(gammel):]}) for k in kontrakt.klausuler or []]
    return kontrakt.model_copy(update={"id": ny_id, "klausuler": klausuler})


def skal_analyseres(klausul: Any) -> bool:
    """Innledningen (0) og rene overskrifter (6 Forsinkelse) analyseres ikke."""
    if klausul.nummer == "0":
        return False
    tekst = klausul.tekst.strip()
    for del_ in (klausul.nummer, klausul.overskrift or ""):
        if del_ and tekst.startswith(del_):
            tekst = tekst[len(del_):].lstrip(" .:\n")
    return len(tekst) >= MIN_EGEN_TEKST


@_aktivitet("klassifiser")
def klassifiser(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Klausul → begrepene den regulerer (de sikreste, høyst MAKS_BEGREPER_PER_KLAUSUL)."""
    klient = avh.beslutning()
    b = klient.klassifiser(_klausul(avh, steg))
    valgt = list(b.valgt or []) if isinstance(b.valgt, list) else []
    p = {s.alternativ: s.sannsynlighet for s in b.sannsynligheter or []}
    begreper = sorted(valgt, key=lambda x: -p.get(x, 0.0))[:MAKS_BEGREPER_PER_KLAUSUL]
    return Resultat({"begreper": begreper, "utfall": _verdi(b.utfall), "kostnad_usd": avh.kostnad(klient)},
                    {"begreper": begreper, "beslutning": _dump(b)})


@_aktivitet("finn_kandidater")
def finn_kandidater(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Klausul og begreper → rerangerte kandidatledd (≤ 30)."""
    kandidater = avh.retriever.finn_kandidater(_klausul(avh, steg), list(steg.data["begreper"]), 30)
    return Resultat({"antall": len(kandidater)}, [_dump(k) for k in kandidater])


@_aktivitet("velg_ledd")
def velg_ledd(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Kandidatene → ledd Jev mener gjelder (valgt med p ≥ 0,5)."""
    klient = avh.beslutning()
    kandidater = _kandidater(avh, steg)
    b = klient.velg_ledd(_klausul(avh, steg), kandidater)
    ider = list(b.valgt) if isinstance(b.valgt, list) else []
    return Resultat({"ledd_ider": ider, "utfall": _verdi(b.utfall), "kostnad_usd": avh.kostnad(klient)},
                    {"ledd_ider": ider, "beslutning": _dump(b)})


OMFANG_BEGREP = "kj:Virkeomrade"


@_aktivitet("hent_kontraktsfakta")
def hent_kontraktsfakta(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Kontrakt → Kontraktsfakta, kildekontrollert i verify/ (felt uten støtte i kontrakten blir ukjente)."""
    from verify import kontroller_kontraktsfakta

    kontrakt = _kontrakt(avh, steg.kjoring_id)
    klient = avh.llm()
    fakta = kontroller_kontraktsfakta(klient.hent_kontraktsfakta(kontrakt), kontrakt)
    return Resultat({"omfang": _verdi(fakta.omfang), "vederlag_kr": fakta.vederlag_kr,
                     "omfatter_rett_til_grunn": fakta.omfatter_rett_til_grunn,
                     "kostnad_usd": avh.kostnad(klient)}, _dump(fakta))


def _kontraktsfakta(avh: Avhengigheter, kjoring_id: str) -> dict | None:
    """Lagrede Kontraktsfakta, eller None når steget ikke kjørte (eldre kjøringer, eller det feilet)."""
    p = avh.lager.hent_steg(kjoring_id, "hent_kontraktsfakta", idempotensnokkel("hent_kontraktsfakta", None, None))
    return p["data"] if p else None


def _kontraktsfakta_tekst(kontraktsfakta: dict | None) -> str:
    """Kontrollerte fakta om hele kontrakten som tillegg til eskaleringsspørsmålet. Ukjente felt utelates."""
    kf = kontraktsfakta or {}
    deler = []
    if kf.get("omfatter_rett_til_grunn") is not None:
        deler.append("avtalen omfatter rett til grunn" if kf["omfatter_rett_til_grunn"]
                     else "avtalen omfatter ikke rett til grunn")
    if kf.get("vederlag_kr") is not None:
        deler.append(f"samlet vederlag er {kf['vederlag_kr']:.0f} kr")
    return (" Fakta om hele kontrakten, kontrollert mot kontraktsteksten: " + "; ".join(deler) + ".") if deler else ""


def _med_kontraktsfakta(fakta, kontraktsfakta: dict | None):
    """Fyller tomme vederlag_kr og omfatter_rett_til_grunn fra hele kontrakten. Klausulen selv vinner."""
    if not kontraktsfakta:
        return fakta
    fyll = {f: kontraktsfakta.get(f) for f in ("vederlag_kr", "omfatter_rett_til_grunn")
            if f in type(fakta).model_fields and getattr(fakta, f) is None and kontraktsfakta.get(f) is not None}
    return fakta.model_copy(update=fyll) if fyll else fakta


@_aktivitet("hent_fakta")
def hent_fakta(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Klausul og begrep → Fakta. Begreper uten Fakta-klasse (kj:Frist …) gir har_fakta = false."""
    from llm import IngenFaktaklasse

    klient = avh.llm()
    try:
        fakta = klient.hent_fakta(_klausul(avh, steg), steg.begrep)
    except IngenFaktaklasse:
        return Resultat({"har_fakta": False}, None)
    return Resultat({"har_fakta": True, "kostnad_usd": avh.kostnad(klient)}, _dump(fakta))


@_aktivitet("sjekk_regler")
def sjekk_regler(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Fakta → regelbrudd, delt i lovbrudd (R-…) og playbookbrudd (P-…)."""
    from llm.skjema import faktaklasse
    from verify import lovbrudd, playbookbrudd

    fakta = faktaklasse(steg.begrep).model_validate(_data(avh, steg.kjoring_id, "hent_fakta", steg.klausul_id,
                                                          steg.begrep))
    fakta = _med_kontraktsfakta(fakta, _kontraktsfakta(avh, steg.kjoring_id))
    klient = avh.beslutning()
    brudd = avh.verifier(klient, _ledd_oppslag(avh, [])).sjekk_regler(fakta, steg.begrep)

    def kort(liste):
        return [{"regel_id": b.regel_id, "begrep": b.begrep, "ledd_id": b.ledd_id} for b in liste]
    return Resultat({"lovbrudd": kort(lovbrudd(brudd)), "playbookbrudd": kort(playbookbrudd(brudd)),
                     "kostnad_usd": avh.kostnad(klient)}, [_dump(b) for b in brudd])


@_aktivitet("vurder")
def vurder(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Klausul, valgte ledd og playbookens fritekstregler for begrepene → Vurdering."""
    kandidater = _kandidater(avh, steg)
    ledd = _valgte_ledd(avh, steg, kandidater) or [k.ledd for k in kandidater[:3]]
    begreper = set(steg.data["begreper"])
    regler = [r for r in avh.playbook() if r.begrep in begreper and r.instruksjon]
    klient = avh.beslutning()
    b = klient.vurder(_klausul(avh, steg), ledd, regler)
    return Resultat({"vurdering": b.valgt, "utfall": _verdi(b.utfall), "kostnad_usd": avh.kostnad(klient)},
                    _dump(b))


@_aktivitet("eskaler")
def eskaler(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Usikker vurdering → LLM med resonnering (Sonnet under utvikling, Opus senere)."""
    kandidater = _kandidater(avh, steg)
    ledd = _valgte_ledd(avh, steg, kandidater) or [k.ledd for k in kandidater[:3]]
    klausul = _klausul(avh, steg)
    sporsmal = (f"Strider klausul {klausul.nummer} mot lovleddene (ufravikelig til skade for forbrukeren), "
                "avviker den fra byråets regler, er den i samsvar, eller kan det ikke avgjøres ut fra teksten?")
    sporsmal += _kontraktsfakta_tekst(_kontraktsfakta(avh, steg.kjoring_id))
    klient = avh.llm()
    e = klient.eskaler([klausul], ledd, sporsmal)
    return Resultat({"vurdering": _verdi(e.vurdering), "usikker": bool(e.usikker),
                     "kostnad_usd": avh.kostnad(klient)}, _dump(e))


def _funnledd(avh: Avhengigheter, steg: Steg, kandidater: list, regelbrudd: list) -> list:
    """Leddene funnet kan sitere: valgte ledd, leddene regelbruddene peker på og eskaleringens sitater."""
    oppslag = _ledd_oppslag(avh, kandidater)
    ledd = {lv.id: lv for lv in _valgte_ledd(avh, steg, kandidater)}
    ider = [b.ledd_id for b in regelbrudd if b.ledd_id]
    e = avh.lager.hent_steg(steg.kjoring_id, "eskaler", steg.klausul_id)
    if e is not None:
        ider += [s["ledd_id"] for s in (e["data"] or {}).get("sitater") or []]
    for i in ider:
        if i not in ledd:
            try:
                ledd[i] = oppslag(i)
            except LookupError:
                log.warning("Fant ikke ledd %s for %s", i, steg.klausul_id)
    return list(ledd.values()) or [k.ledd for k in kandidater[:3]]


def _relevante_brudd(regelbrudd: list, vurdering: str) -> list:
    if vurdering == "STRIDER_MOT_LOV":
        return [b for b in regelbrudd if b.regel_id.startswith("R-")]
    if vurdering == "AVVIK_PLAYBOOK":
        return [b for b in regelbrudd if b.regel_id.startswith("P-")]
    return regelbrudd


@_aktivitet("skriv_funn")
def skriv_funn(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Klausul, ledd, vurdering og regelbrudd → FunnUtkast (begrunnelse, ny tekst, påstander med sitat)."""
    from llm import PROMPTVERSJONER

    kandidater = _kandidater(avh, steg)
    brudd = _relevante_brudd(_regelbrudd(avh, steg), steg.data["vurdering"])
    ledd = _funnledd(avh, steg, kandidater, brudd)
    klient = avh.llm()
    utkast = klient.skriv_funn(_klausul(avh, steg), ledd, steg.data["vurdering"], brudd)
    return Resultat({"pastander": len(utkast.pastander or []), "kostnad_usd": avh.kostnad(klient)},
                    {"utkast": _dump(utkast), "promptversjon": PROMPTVERSJONER.get("skriv")})


def _ny_id() -> str:
    from ulid import ULID

    return str(ULID())


@_aktivitet("verifiser_sitater")
def verifiser_sitater(avh: Avhengigheter, steg: Steg) -> Resultat:
    """FunnUtkast → sitater med Verifisering. Lager funnet og skriver funn og sitater til lagret.

    Med data.mal = "budsjett" fantes ikke noe utkast (budsjettet var brukt opp): funnet får en fast
    begrunnelse, ingen sitater og status uverifisert.
    """
    from review.typer import Funn, FunnUtkast, Sitat

    d = steg.data
    vurdering = d["vurdering"]
    brudd = _relevante_brudd(_regelbrudd(avh, steg), vurdering)
    kostnad = 0.0
    if d.get("mal"):
        regeltekst = "; ".join(f"{b.regel_id}: {b.krav}" for b in brudd)
        begrunnelse = (f"Ikke ferdig vurdert: budsjettet for kjøringen var brukt opp. Foreløpig vurdering "
                       f"{vurdering} (avgjort av {d['avgjort_av']})." + (f" Regelbrudd: {regeltekst}." if brudd else ""))
        utkast = FunnUtkast(begrunnelse=begrunnelse, alvorlighet="hoy" if brudd and vurdering == "STRIDER_MOT_LOV"
                            else "middels", pastander=[])
        promptversjon = None
    else:
        lagret = _data(avh, steg.kjoring_id, "skriv_funn", steg.klausul_id)
        utkast = FunnUtkast.model_validate(lagret["utkast"])
        promptversjon = lagret.get("promptversjon")
    sitater = []
    if utkast.pastander:
        klient = avh.beslutning()
        verifier = avh.verifier(klient, _ledd_oppslag(avh, _kandidater(avh, steg)))
        for p in utkast.pastander:
            v = verifier.verifiser(p.sitat, p.tekst)
            sitater.append(Sitat(ledd_id=p.sitat.ledd_id, tekst=p.sitat.tekst, verifisering=v))
        kostnad = avh.kostnad(klient)
    begrunnelse = utkast.begrunnelse
    if vurdering == "AVVIK_PLAYBOOK":
        from playbook import EKSEMPELMERKNAD, EKSEMPELREGLER
        if EKSEMPELREGLER:
            begrunnelse = f"{begrunnelse} {EKSEMPELMERKNAD}"
    verifisert = bool(sitater) and all(_verdi(s.verifisering.status) == "verifisert" for s in sitater)
    funn = Funn(id=_ny_id(), kjoring_id=steg.kjoring_id, klausul_id=steg.klausul_id, type=FUNNTYPE[vurdering],
                begrep=d["begrep"], vurdering=vurdering, alvorlighet=_verdi(utkast.alvorlighet),
                begrunnelse=begrunnelse, forslag_tekst=utkast.forslag_tekst, sitater=sitater,
                regelbrudd=brudd, avgjort_av=d["avgjort_av"],
                status="verifisert" if verifisert else "uverifisert", promptversjon=promptversjon)
    rad = _dump(funn)
    return Resultat({"funn_id": funn.id, "status": rad["status"], "kostnad_usd": kostnad}, rad,
                    funn=[rad], erstatt_klausul=(steg.klausul_id,))


@_aktivitet("fullstendighet")
def fullstendighet(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Påkrevde begreper som ingen klausul ble klassifisert med, sjekkes mot hele kontrakten (regulerer).

    Regulerer kontrakten ikke begrepet, blir det et funn av typen «mangel» med klausul_id null.
    Valg (agenten): vurdering STRIDER_MOT_LOV som i eksempelet i docs §8, status uverifisert fordi
    funnet ikke har sitat.
    """
    from review.typer import Funn

    kontrakt = _kontrakt(avh, steg.kjoring_id)
    type_ = _verdi(kontrakt.type)
    funnet = set(steg.data.get("funnet_begreper") or [])
    klient = avh.beslutning()
    beslutninger, funn = [], []
    for b in avh.begreper():
        if type_ not in (b.pakrevd_i or []) or b.id in funnet:
            continue
        besl = klient.regulerer(kontrakt, b)
        beslutninger.append({"begrep": b.id, "beslutning": _dump(besl)})
        if besl.valgt is False:
            p = next((s.sannsynlighet for s in besl.sannsynligheter or []), None)
            lov = f" ({b.lov})" if getattr(b, "lov", None) else ""
            funn.append(Funn(
                id=_ny_id(), kjoring_id=steg.kjoring_id, klausul_id=None, type="mangel", begrep=b.id,
                vurdering="STRIDER_MOT_LOV", alvorlighet="middels", sitater=[], regelbrudd=[],
                begrunnelse=(f"Kontrakten regulerer ikke {b.pref_label.lower()}{lov}, som skal være med i en kontrakt "
                             f"om oppføring av bolig." + (f" Jev: sannsynlighet {p:.2f} for at den gjør det." if p is not None
                                                          else "")),
                avgjort_av="jev", status="uverifisert"))
    if (omfang := _omfangsfunn(avh, steg.kjoring_id)) is not None:
        funn.insert(0, omfang)
    rader = [_dump(f) for f in funn]
    return Resultat({"funn": [{"funn_id": r["id"], "begrep": r["begrep"], "status": r["status"]} for r in rader],
                     "kostnad_usd": avh.kostnad(klient)},
                    {"beslutninger": beslutninger, "funn": rader}, funn=rader, erstatt_klausul=(None,))


OMFANG_FAST_TEKST = ("Kontrakten ser ut til å gjelde noe annet enn oppføring av ny bolig for en forbruker, og da "
                     "gjelder ikke bustadoppføringslova (§ 1). Funnene er vurdert etter den loven.")


def _omfangsfunn(avh: Avhengigheter, kjoring_id: str):
    """Varsel når Kontraktsfakta sier «utenfor» med et kontrollert sitat (docs/kontraktsendringer/004).

    Valg (agenten): bare «utenfor» gir varsel, ikke «uavklart», så vanlige kontrakter ikke får støy.
    Gjennomgangen fortsetter alltid. Funnet er uverifisert, så advokaten tar stilling.
    """
    from review.typer import Funn

    kf = _kontraktsfakta(avh, kjoring_id)
    if not kf or kf.get("omfang") != "utenfor":
        return None
    sitat = next((s["tekst"] for s in kf.get("sitater") or [] if s.get("felt") == "omfang"), None)
    begrunnelse = (kf.get("omfang_begrunnelse") or OMFANG_FAST_TEKST) + (f" Grunnlag i kontrakten: «{sitat}»."
                                                                       if sitat else "")
    return Funn(id=_ny_id(), kjoring_id=kjoring_id, klausul_id=None, type="avvik", begrep=OMFANG_BEGREP,
                vurdering="KAN_IKKE_AVGJORES", alvorlighet="hoy", sitater=[], regelbrudd=[],
                begrunnelse="Kontrakten kan være utenfor bustadoppføringslova. " + begrunnelse,
                avgjort_av="opus", status="uverifisert")


def _sitat_fra_lager(s: dict) -> dict:
    """Sitat-tabellen har bare ordrett og status; Jev-beslutningen bak støttesjekken ligger i steg_resultat."""
    ut = {"ledd_id": s["ledd_id"], "tekst": s["tekst"]}
    if s.get("verifisering"):
        ut["verifisering"] = s["verifisering"]
    elif s.get("status"):
        ut["verifisering"] = {"ordrett": bool(s.get("ordrett")), "status": s["status"],
                              "stotter": {"type": "STOTTER_PASTAND", "konfidens": 0.0, "utfall": "avsta",
                                          "terskel": 0.0, "modell": "lagret"}}
    return ut


@_aktivitet("skriv_docx")
def skriv_docx(avh: Avhengigheter, steg: Steg) -> Resultat:
    """Kontrakt, kildefil og funn → .docx med kommentarer ved siden av kildefila. Gir docx_ref (sti).

    Funn advokaten har avvist, tas ikke med. Resultatet lagres ikke i steg_resultat: steget kjøres
    på nytt etter advokatens vurderinger og skal da skrive fila fra gjeldende status (fila
    overskrives, så nye forsøk gir samme resultat).

    Med data.bare_tilstand (kjøringen feilet) skrives bare Kjoring-tilstanden, og ingenting lagres.
    """
    from review.typer import Funn

    if steg.data.get("bare_tilstand"):
        return Resultat({"docx_ref": None}, lagre=False)
    kontrakt = _kontrakt(avh, steg.kjoring_id)
    kilde = _fil(steg.data["fil_ref"])
    funn = [Funn.model_validate({**f, "sitater": [_sitat_fra_lager(s) for s in f.get("sitater") or []]})
            for f in avh.lager.hent_funn(steg.kjoring_id) if f.get("status") != "avvist"]
    innhold = avh.skriver.skriv(kontrakt, kilde.read_bytes(), funn)
    ut = kilde.with_name(f"{kilde.stem}-kommentert.docx")
    ut.write_bytes(innhold)
    ref = str(ut.relative_to(_rot())) if ut.is_relative_to(_rot()) else str(ut)
    avh.lager.sett_docx_ref(steg.kjoring_id, ref)
    return Resultat({"docx_ref": ref, "funn": len(funn)}, {"docx_ref": ref}, lagre=False)


AKTIVITETER = {f.__name__: f for f in (parse_kontrakt, hent_kontraktsfakta, klassifiser, finn_kandidater, velg_ledd, hent_fakta, sjekk_regler,
                                       vurder, eskaler, skriv_funn, verifiser_sitater, fullstendighet, skriv_docx)}
