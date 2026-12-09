"""OpperLLM: LLMClient mot Claude via Opper sitt Anthropic-kompatible messages-endepunkt.

Hver metode gjør ett kall (to ved ugyldig svar) til /v3/compat/v1/messages med modellen for sin rolle.
Modellen svarer ved å kalle ett verktøy med JSON-skjema; svaret valideres mot Pydantic-typene.
Ugyldig svar gir ett nytt forsøk med feilen i prompten (en ny forespørsel, så signerte
thinking-blokker aldri sendes tilbake), og deretter UgyldigUtdata.
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from schema.python.kontrakt import Eskalering, FunnUtkast, Kontraktsfakta

from . import prompter as P
from .cache import IngenCache, MinneCache, Svarcache, cachenokkel
from .skjema import (
    begrepstittel,
    er_ordrett,
    eskalering_skjema,
    fakta_skjema,
    faktaklasse,
    funn_skjema,
    kontraktsfakta_skjema,
    valider_sitater,
)

log = logging.getLogger("llm")

STI = "/v3/compat/v1/messages"
# send() legger kostnaden fra svarheaderen x-opper-cost inn i svaret under dette feltet.
KOSTNAD_FELT = "_opper_kostnad_usd"

MAKS_TOKENS = {"fakta": 4000, "kontraktsfakta": 4000, "skriv": 8000, "eskaler": 16000}
INNSATS = {"fakta": "low", "kontraktsfakta": "low", "skriv": "medium", "eskaler": "high"}  # output_config.effort
# Roller som bruker modellen til en annen rolle (MODELLER har bare fakta, skriv og eskaler; port G8).
MODELLROLLE = {"kontraktsfakta": "fakta"}


class LLMFeil(RuntimeError):
    pass


class UgyldigUtdata(LLMFeil):
    """Modellen ga ugyldig utdata to ganger på rad."""


@dataclass
class Kall:
    """Ett kall (eller cachetreff) mot modellen. kostnad_usd er 0 ved cachetreff, None hvis ukjent."""
    rolle: str
    modell: str
    forsok: int
    cachetreff: bool
    kostnad_usd: float | None
    sekunder: float
    usage: dict = field(default_factory=dict)


def _verdi(obj: Any, navn: str) -> Any:
    v = obj.get(navn) if isinstance(obj, dict) else getattr(obj, navn, None)
    return getattr(v, "value", v)


def _klausul_xml(k: Any) -> str:
    sti = " > ".join(_verdi(k, "sti") or [])
    hode = f'<klausul id="{_verdi(k, "id")}" nummer="{_verdi(k, "nummer")}"'
    if overskrift := _verdi(k, "overskrift"):
        hode += f' overskrift="{overskrift}"'
    if sti:
        hode += f' sti="{sti}"'
    return f"{hode}>\n{_verdi(k, 'tekst')}\n</klausul>"


def _ledd_xml(ledd: list) -> str:
    deler = [f'<ledd id="{_verdi(l, "id")}" lov="{_verdi(l, "lov_kort")}" paragraf="§ {_verdi(l, "paragraf")}" '
             f'ledd="{_verdi(l, "ledd_nr")}">\n{_verdi(l, "tekst")}\n</ledd>' for l in ledd]
    return "\n".join(deler) if deler else "(ingen ledd)"


def _ikke_ordrette(sitater: list, tekst_for: dict[str, str]) -> list[str]:
    return [f"{_verdi(s, 'ledd_id')}: «{_verdi(s, 'tekst')}»" for s in sitater
            if not er_ordrett(_verdi(s, "tekst"), tekst_for.get(_verdi(s, "ledd_id"), ""))]


class OpperLLM:
    """LLMClient. send(sti, kropp) -> dict er én HTTP-forespørsel til Opper."""

    def __init__(self, send: Callable[[str, dict], dict], modeller: dict[str, str],
                 cache: Svarcache | None = None) -> None:
        self._send = send
        self.modeller = dict(modeller)
        self.cache: Svarcache = cache if cache is not None else MinneCache()
        self.kall: list[Kall] = []
        self.promptversjoner = dict(P.PROMPTVERSJONER)

    @property
    def kostnad_usd(self) -> float:
        """Sum av kjent kostnad for alle kall denne klienten har gjort."""
        return sum(k.kostnad_usd or 0.0 for k in self.kall)

    # --- LLMClient -------------------------------------------------------------------------------

    def hent_fakta(self, klausul, begrep):
        klasse = faktaklasse(begrep)
        klausul_id, tekst = _verdi(klausul, "id"), _verdi(klausul, "tekst")
        bruker = (f"Begrep: {begrep} ({begrepstittel(begrep)})\n\n{_klausul_xml(klausul)}\n\n"
                  "Hent ut faktaene for begrepet og kall lever_fakta.")

        def tolk(inn: dict, siste: bool):
            fakta = klasse.model_validate({**inn, "klausul_id": klausul_id, "begrep": begrep})
            if not er_ordrett(fakta.sitat, tekst):
                if not siste:
                    raise ValueError(f"sitat er ikke et ordrett utdrag av klausulen: «{fakta.sitat}»")
                # Uten belegg i klausulen er faktaene ukjente, så reglene ikke dømmer på et feillest tall.
                log.warning("llm fakta: sitatet er ikke ordrett etter to forsøk; faktaene for %s settes som ukjente", begrep)
                return klasse.model_validate({"klausul_id": klausul_id, "begrep": begrep, "sitat": fakta.sitat})
            return fakta

        verktoy = {"name": "lever_fakta", "description": f"Lever faktaene for {begrep} fra klausulen.",
                   "input_schema": fakta_skjema(klasse)}
        return self._kjor("fakta", P.FAKTA_SYSTEM, bruker, verktoy, tolk)

    def hent_kontraktsfakta(self, kontrakt):
        klausuler = _verdi(kontrakt, "klausuler") or []
        kontrakt_id = _verdi(kontrakt, "id")
        kilde = "\n".join(_verdi(k, "tekst") or "" for k in klausuler)
        bruker = ("<kontrakt>\n" + "\n\n".join(_klausul_xml(k) for k in klausuler) + "\n</kontrakt>\n\n"
                  "Hent ut kontraktsfaktaene og kall lever_kontraktsfakta.")

        def tolk(inn: dict, siste: bool):
            fakta = Kontraktsfakta.model_validate({**inn, "kontrakt_id": kontrakt_id})
            ikke = [s.tekst for s in fakta.sitater or [] if not er_ordrett(s.tekst, kilde)]
            if ikke and not siste:
                raise ValueError("Disse sitatene er ikke ordrette utdrag av kontrakten: "
                                 + "; ".join(f"«{t}»" for t in ikke))
            return fakta

        verktoy = {"name": "lever_kontraktsfakta", "description": "Lever faktaene om hele kontrakten.",
                   "input_schema": kontraktsfakta_skjema()}
        return self._kjor("kontraktsfakta", P.KONTRAKTSFAKTA_SYSTEM, bruker, verktoy, tolk)

    def skriv_funn(self, klausul, ledd, vurdering, regelbrudd):
        tekst_for = {_verdi(l, "id"): _verdi(l, "tekst") for l in ledd}
        brudd = "\n".join(
            f"- {_verdi(b, 'regel_id')}: {_verdi(b, 'felt')} = {json.dumps(_verdi(b, 'verdi'), ensure_ascii=False)}"
            f" (krav: {_verdi(b, 'krav')}{', ledd ' + _verdi(b, 'ledd_id') if _verdi(b, 'ledd_id') else ''})"
            for b in regelbrudd) or "(ingen)"
        bruker = (f"<vurdering>{getattr(vurdering, 'value', vurdering)}</vurdering>\n\n<regelbrudd>\n{brudd}\n</regelbrudd>\n\n"
                  f"{_klausul_xml(klausul)}\n\n{_ledd_xml(ledd)}\n\nSkriv funnet og kall lever_funn.")

        def tolk(inn: dict, siste: bool):
            utkast = FunnUtkast.model_validate(inn)
            sitater = [p.sitat for p in utkast.pastander or []]
            valider_sitater(sitater, set(tekst_for))
            if not siste and (feil := _ikke_ordrette(sitater, tekst_for)):
                raise ValueError("Disse sitatene er ikke ordrette utdrag av leddet de viser til:\n" + "\n".join(feil))
            return utkast

        verktoy = {"name": "lever_funn", "description": "Lever funnet.",
                   "input_schema": funn_skjema(list(tekst_for))}
        return self._kjor("skriv", P.SKRIV_SYSTEM, bruker, verktoy, tolk)

    def eskaler(self, klausuler, ledd, sporsmal):
        tekst_for = {_verdi(l, "id"): _verdi(l, "tekst") for l in ledd}
        bruker = ("\n\n".join(_klausul_xml(k) for k in klausuler) + f"\n\n{_ledd_xml(ledd)}\n\n"
                  f"<sporsmal>{sporsmal}</sporsmal>\n\nVurder saken og kall lever_vurdering.")

        def tolk(inn: dict, siste: bool):
            eskalering = Eskalering.model_validate(inn)
            valider_sitater(eskalering.sitater or [], set(tekst_for))
            if not siste and (feil := _ikke_ordrette(eskalering.sitater or [], tekst_for)):
                raise ValueError("Disse sitatene er ikke ordrette utdrag av leddet de viser til:\n" + "\n".join(feil))
            return eskalering

        verktoy = {"name": "lever_vurdering", "description": "Lever vurderingen.",
                   "input_schema": eskalering_skjema(list(tekst_for))}
        return self._kjor("eskaler", P.ESKALER_SYSTEM, bruker, verktoy, tolk)

    # --- felles -------------------------------------------------------------------------------------

    def _kropp(self, rolle: str, system: str, bruker: str, verktoy: dict) -> dict:
        # Claude 5.5-modellene avviser tvunget tool_choice og budget_tokens: auto + instruks, adaptiv thinking.
        return {
            "model": self.modeller[MODELLROLLE.get(rolle, rolle)],
            "max_tokens": MAKS_TOKENS[rolle],
            "system": system,
            "messages": [{"role": "user", "content": bruker}],
            "tools": [verktoy],
            "tool_choice": {"type": "auto"},
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": INNSATS[rolle]},
        }

    def _kjor(self, rolle: str, system: str, bruker: str, verktoy: dict, tolk: Callable[[dict, bool], Any]):
        feil: str | None = None
        forrige = ""
        for forsok in (1, 2):
            tekst = bruker if feil is None else bruker + P.RETTING.format(feil=feil, forrige=forrige)
            kropp = self._kropp(rolle, system, tekst, verktoy)
            nokkel = cachenokkel(kropp["model"], kropp)
            svar, treff = self._hent(rolle, forsok, nokkel, kropp)
            try:
                inn = self._verktoyinput(svar, verktoy["name"])
                forrige = json.dumps(inn, ensure_ascii=False)
                resultat = tolk(inn, forsok == 2)
            except (ValidationError, ValueError) as e:
                feil = str(e)
                if not forrige:
                    forrige = "(ingen gyldig verktøykall)"
                log.warning("llm %s: ugyldig svar i forsøk %d: %s", rolle, forsok, feil[:300])
                continue
            if not treff:
                self.cache.lagre(nokkel, kropp["model"], svar)
            return resultat
        raise UgyldigUtdata(f"{rolle}: ugyldig svar fra {self.modeller[MODELLROLLE.get(rolle, rolle)]} etter to forsøk: {feil}")

    def _hent(self, rolle: str, forsok: int, nokkel: str, kropp: dict) -> tuple[dict, bool]:
        start = time.monotonic()
        if (svar := self.cache.hent(nokkel)) is not None:
            self.kall.append(Kall(rolle, kropp["model"], forsok, True, 0.0, 0.0, svar.get("usage") or {}))
            log.info("llm %s: cachetreff (%s)", rolle, kropp["model"])
            return svar, True
        svar = self._send(STI, kropp)
        kostnad = svar.pop(KOSTNAD_FELT, None)
        usage = svar.get("usage") or {}
        if kostnad is None:
            kostnad = usage.get("cost")
        sek = time.monotonic() - start
        self.kall.append(Kall(rolle, kropp["model"], forsok, False, kostnad, sek, usage))
        log.info("llm %s: %s forsøk %d, %.1f s, kostnad %s USD, tokens inn/ut %s/%s", rolle, kropp["model"], forsok,
                 sek, kostnad, usage.get("input_tokens"), usage.get("output_tokens"))
        return svar, False

    @staticmethod
    def _verktoyinput(svar: dict, navn: str) -> dict:
        stopp = svar.get("stop_reason")
        if stopp == "refusal":
            raise LLMFeil(f"Modellen avslo forespørselen: {svar.get('stop_details')}")
        if stopp == "max_tokens":
            raise ValueError("Svaret ble kuttet ved max_tokens. Svar kortere.")
        # content kan starte med thinking-blokker (med signature); finn verktøykallet etter type og navn.
        for blokk in svar.get("content") or []:
            if blokk.get("type") == "tool_use" and blokk.get("name") == navn:
                inn = blokk.get("input")
                if not isinstance(inn, dict):
                    raise ValueError(f"{navn} ble kalt uten et JSON-objekt")
                return inn
        raise ValueError(f"Svaret inneholdt ikke et kall til verktøyet {navn}. Du må kalle {navn}.")


def lag_cache(innstillinger: dict) -> Svarcache:
    return MinneCache() if innstillinger.get("budsjett", {}).get("cache", True) else IngenCache()
