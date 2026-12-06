"""DecisionClient mot Opper `POST {opper.base_url}/v3/compat/decisions` (Jev).

Hver metode bygger spørsmål, sender rå kildetekst (`Kildetekst`) som `input` og mapper svaret
til en `Beslutning` med `MAPPING`. Modell fra `modeller.beslutning` i config, terskler fra
decision/terskler.yaml. Nøkkelen hentes med `config.opper_nokkel()` først ved første kall.

HTTP-feil kastes videre (Temporal prøver på nytt). De blir ikke gjort om til «avsta».
"""
from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import yaml

from config import innstillinger, opper_nokkel
from decision.begreper import last_begreper
from decision.cache import IngenCache, Kall, Kostnadsteller, MinneCache, SvarCache, foresporsel_hash
from decision.kildetekst import Kildetekst
from decision.mapping import MAKS_SPORSMAL, MAPPING
from schema.python.kontrakt import Begrep, Beslutning, Kandidat, Klausul, Kontrakt, Ledd, Playbookregel

STI = "/v3/compat/decisions"
TERSKEL_FIL = Path(__file__).resolve().with_name("terskler.yaml")
VURDERINGER = {
    "SAMSVAR": "Klausulen gir forbrukeren minst de rettighetene lovleddene gir, og bryter ingen av byråets regler.",
    "STRIDER_MOT_LOV": "Klausulen gir forbrukeren dårligere rettigheter enn lovleddene, som ikke kan fravikes "
                       "til skade for forbrukeren.",
    "AVVIK_PLAYBOOK": "Klausulen er lovlig, men bryter en av byråets regler.",
    "KAN_IKKE_AVGJORES": "Teksten er ikke nok til å avgjøre spørsmålet.",
}


def les_terskler(sti: Path = TERSKEL_FIL) -> dict[str, float]:
    data = yaml.safe_load(sti.read_text(encoding="utf-8")) or {}
    return {k: float(v) for k, v in data.items()}


def _klausulmerke(klausul: Any) -> str:
    return str(klausul.id).rsplit("/", 1)[-1]


def _begrepstekst(b: Any) -> str:
    """pref_label, alt_labels, definisjon og lovforankring som tekst til instruksjonen."""
    deler = [f"«{b.pref_label}» ({b.id})"]
    if getattr(b, "definisjon", None):
        deler.append(f"Definisjon: {b.definisjon}")
    if getattr(b, "alt_labels", None):
        deler.append("Også kalt: " + ", ".join(b.alt_labels) + ".")
    if getattr(b, "lov", None):
        deler.append(f"Regulert i {b.lov}.")
    return " ".join(deler)


def _regeltekst(r: Any) -> str:
    tekst = f"{r.id}: {r.beskrivelse}"
    if getattr(r, "instruksjon", None):
        tekst += f" ({r.instruksjon})"
    return tekst


class JevKlient:
    """DecisionClient (contracts/protocols.py) mot Opper Decisions.

    Alle argumentene er valgfrie, så `JevKlient()` virker uten nettverk og uten nøkkel
    til første kall. `transport` (httpx) og `nokkel` kan byttes i tester.
    """

    def __init__(self, *, modell: str | None = None, terskler: dict[str, float] | None = None,
                 begreper: list[Any] | None = None, cache: SvarCache | None = None,
                 teller: Kostnadsteller | None = None, transport: httpx.BaseTransport | None = None,
                 base_url: str | None = None, nokkel: Callable[[], str] = opper_nokkel,
                 tidsavbrudd_s: float = 8.0) -> None:
        oppsett = innstillinger()
        self.modell = modell or oppsett["modeller"]["beslutning"]
        self.terskler = terskler if terskler is not None else les_terskler()
        self._begreper = begreper
        if cache is None:
            cache = MinneCache() if oppsett.get("budsjett", {}).get("cache", True) else IngenCache()
        self.cache = cache
        self.teller = teller or Kostnadsteller()
        self._base_url = (base_url or oppsett["opper"]["base_url"]).rstrip("/")
        self._nokkel = nokkel
        self._transport = transport
        self._tidsavbrudd = tidsavbrudd_s
        self._http: httpx.Client | None = None

    # --- DecisionClient ---------------------------------------------------------------

    def klassifiser(self, klausul: Klausul) -> Beslutning:
        """Ett predicate per begrep i ontologien. valgt = BegrepId-ene klausulen gjelder."""
        nr = _klausulmerke(klausul)
        sporsmal = [{"type": "predicate", "name": b.id,
                     "instructions": f"Regulerer klausulen [{nr}] begrepet {_begrepstekst(b)}? "
                                     "Svar ja bare hvis klausulen selv fastsetter vilkår om dette, "
                                     "ikke hvis den bare nevner det i forbifarten."}
                    for b in self.begreper]
        return self._beslutt("KLASSIFISER_BEGREP", Kildetekst.fra_klausul(klausul), sporsmal)

    def velg_ledd(self, klausul: Klausul, kandidater: list[Kandidat]) -> Beslutning:
        """Ett predicate per kandidatledd (≤ 32 per kall). valgt = LeddId-ene som gjelder."""
        nr = _klausulmerke(klausul)
        ledd, sett = [], set()
        for k in kandidater:
            if k.ledd.id not in sett:
                sett.add(k.ledd.id)
                ledd.append(k.ledd)
        if not ledd:
            return self._tom("VELG_LEDD", [])
        kilde = Kildetekst.fra_klausul(klausul)
        for lv in ledd:
            kilde = kilde + Kildetekst.fra_ledd(lv)
        sporsmal = [{"type": "predicate", "name": lv.id,
                     "instructions": f"Regulerer lovleddet [{lv.id}] direkte det klausulen [{nr}] fastsetter, "
                                     "slik at klausulen må vurderes mot dette leddet?"}
                    for lv in ledd]
        return self._beslutt("VELG_LEDD", kilde, sporsmal)

    def vurder(self, klausul: Klausul, ledd: list[Ledd], regler: list[Playbookregel]) -> Beslutning:
        """Choice over de fire Vurdering-verdiene. Input er bare klausul og lovledd.

        Playbookreglene står i beskrivelsen av AVVIK_PLAYBOOK, med vilkåret «bryter». I røyktesten ga
        regler i instruksjonen AVVIK ≈ 0,3–0,5 enten regelen var brutt eller ikke; i beskrivelsen skilte
        Jev litt (brutt 0,13–0,25, oppfylt 0,07–0,10). Jev håndhever ikke playbookregler pålitelig.
        """
        nr = _klausulmerke(klausul)
        kilde = Kildetekst.fra_klausul(klausul)
        for lv in ledd:
            kilde = kilde + Kildetekst.fra_ledd(lv)
        leddliste = ", ".join(f"[{lv.id}]" for lv in ledd) or "(ingen lovledd oppgitt)"
        valg = dict(VURDERINGER)
        if regler:
            valg["AVVIK_PLAYBOOK"] = ("Klausulen er lovlig, men bryter minst én av byråets regler: "
                                      + "; ".join(_regeltekst(r) for r in regler)
                                      + ". En regel som er oppfylt eller ikke gjelder klausulen, er ikke et avvik.")
        else:
            valg["AVVIK_PLAYBOOK"] += " Ingen regler er oppgitt for denne klausulen."
        instruksjon = (f"Vurder klausulen [{nr}] mot lovleddene {leddliste}. Bustadoppføringslova kan ikke "
                       "fravikes til skade for forbrukeren.")
        sporsmal = [{"type": "choice", "name": "vurdering", "instructions": instruksjon,
                     "choices": [{"value": v, "description": d} for v, d in valg.items()]}]
        return self._beslutt("VURDER_SAMSVAR", kilde, sporsmal)

    def stotter(self, ledd: Ledd, pastand: str) -> Beslutning:
        """Støtter leddet påstanden? Påstanden står i instruksjonen; input er bare leddet."""
        if not isinstance(pastand, str) or not pastand.strip():
            raise ValueError("Påstanden mangler")
        sporsmal = [{"type": "predicate", "name": "stotter",
                     "instructions": f"Støtter lovleddet [{ledd.id}] påstanden «{pastand.strip()}»? "
                                     "Svar ja bare hvis leddet selv sier det påstanden sier."}]
        return self._beslutt("STOTTER_PASTAND", Kildetekst.fra_ledd(ledd), sporsmal)

    def regulerer(self, kontrakt: Kontrakt, begrep: Begrep) -> Beslutning:
        """Regulerer kontrakten begrepet? Input er alle klausulene. Brukes av fullstendighet."""
        klausuler = list(kontrakt.klausuler or [])
        if not klausuler:
            return self._tom("REGULERER_BEGREP", None)
        kilde = Kildetekst.fra_klausul(klausuler[0])
        for k in klausuler[1:]:
            kilde = kilde + Kildetekst.fra_klausul(k)
        sporsmal = [{"type": "predicate", "name": "regulerer",
                     "instructions": f"Regulerer kontrakten begrepet {_begrepstekst(begrep)}?"}]
        return self._beslutt("REGULERER_BEGREP", kilde, sporsmal)

    # --- intern -----------------------------------------------------------------------

    @property
    def begreper(self) -> list[Any]:
        if self._begreper is None:
            self._begreper = last_begreper()
        return self._begreper

    def _terskel(self, type: str) -> float:
        return self.terskler[type]

    def _tom(self, type: str, valgt: Any) -> Beslutning:
        """Ingenting å spørre om: avstå uten kall."""
        return Beslutning(type=type, valgt=valgt, konfidens=0.0, utfall="avsta", terskel=self._terskel(type),
                          modell=self.modell, latens_ms=0)

    def _beslutt(self, type: str, kilde: Kildetekst, sporsmal: list[dict]) -> Beslutning:
        start = time.monotonic()
        svarene: list[dict] = []
        for i in range(0, len(sporsmal), MAKS_SPORSMAL):
            bit = sporsmal[i:i + MAKS_SPORSMAL]
            kropp = MAPPING.til_foresporsel(type, kilde, bit, self.modell)
            svarene.extend(self._ordne(bit, self._send(type, kropp)))
        b = MAPPING.fra_svar(type, {"answers": svarene}, self._terskel(type), self.modell)
        return Beslutning(**b, latens_ms=int((time.monotonic() - start) * 1000))

    @staticmethod
    def _ordne(sporsmal: list[dict], svar: dict) -> list[dict]:
        """Svarene i spørsmålsrekkefølge, matchet på name. Uten name: posisjon. Mangler: refusal."""
        svarene = svar.get("answers")
        if not isinstance(svarene, list):
            raise ValueError("Svaret fra Opper mangler answers")  # noqa: TRY004
        etter_navn = {a.get("name"): a for a in svarene if a.get("name")}
        ut = []
        for i, s in enumerate(sporsmal):
            a = etter_navn.get(s["name"])
            if a is None and i < len(svarene) and not svarene[i].get("name"):
                a = {**svarene[i], "name": s["name"]}
            ut.append(a or {"type": "refusal", "name": s["name"]})
        return ut

    def _klient(self) -> httpx.Client:
        if self._http is None:
            self._http = httpx.Client(base_url=self._base_url, transport=self._transport, timeout=self._tidsavbrudd)
        return self._http

    def _send(self, type: str, kropp: dict) -> dict:
        nokkel = foresporsel_hash(kropp)
        if (lagret := self.cache.hent(self.modell, nokkel)) is not None:
            self.teller.registrer(Kall(type, self.modell, 0.0, lagret.get("generasjon_id"), 0, True))
            return lagret["svar"]
        start = time.monotonic()
        r = self._klient().post(STI, json=kropp, headers={"Authorization": f"Bearer {self._nokkel()}"})
        latens = int((time.monotonic() - start) * 1000)
        r.raise_for_status()
        svar = r.json()
        kostnad = r.headers.get("x-opper-cost") or r.headers.get("x-generation-cost")
        gen_id = r.headers.get("x-generation-id")
        self.teller.registrer(Kall(type, self.modell, float(kostnad) if kostnad else 0.0, gen_id, latens, False))
        self.cache.lagre(self.modell, nokkel, {"svar": svar, "generasjon_id": gen_id,
                                               "kostnad_usd": float(kostnad) if kostnad else None})
        return svar

