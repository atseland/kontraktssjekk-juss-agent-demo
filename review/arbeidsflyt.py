"""GjennomgangWorkflow: én kontrakt gjennom løypa (docs/kontrakter.md §3, README «Flyt per klausul»).

Workflowen kaller aktivitetene ved navn og importerer ingen domenemoduler, så den er deterministisk
og virker i sandkassen. Den holder bare ID-er, rutingsresultater og kostnad. Alt annet ligger i
steg_resultat.

Rutingsregler (én samlet vurdering og høyst ett funn per klausul, se review/README.md):
  1. Lovbrudd (R-…) fra sjekk_regler → STRIDER_MOT_LOV, avgjort_av «regel», vurder hoppes over.
  2. vurder med utfall «godta» brukes direkte (avgjort_av «jev»).
  3. Ellers eskaler (avgjort_av «opus»), så lenge budsjettet tåler det.
     Playbookbrudd (P-…) gir AVVIK_PLAYBOOK (avgjort_av «regel») når Jev/eskaleringen ikke fant lovstrid.
  4. SAMSVAR gir ikke funn. Alt annet går til skriv_funn og verifiser_sitater.
  5. Et funn med et uverifisert sitat (eller uten sitater) er «uverifisert»; da går kjøringen til
     venter_vurdering og venter på advokat_vurdering for hvert slikt funn.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

with workflow.unsafe.imports_passed_through():
    from review.modeller import GjennomgangInput, Steg
    from review.valg import AKTIVITETSVALG

MAKS_PARALLELLE_KLAUSULER = 4
# Anslått kostnad som reserveres før et kall startes, så parallelle klausuler ikke sprenger budsjettet.
ANSLAG_USD = {"eskaler": 0.03, "skriv_funn": 0.03}
# Holdes av til stegene som ikke vaktes (klassifiser, fakta, Jev-kall, fullstendighet), så summen holder seg under.
RESERVE_USD = 0.03
VENT_PA_VURDERING = timedelta(days=30)
LOVSTRID, PLAYBOOK, SAMSVAR, UAVGJORT = "STRIDER_MOT_LOV", "AVVIK_PLAYBOOK", "SAMSVAR", "KAN_IKKE_AVGJORES"


@workflow.defn(name="GjennomgangWorkflow")
class GjennomgangWorkflow:
    def __init__(self) -> None:
        self._k: dict = {"id": "", "kontrakt_id": "", "status": "mottatt",
                         "fremdrift": {"klausuler": 0, "ferdige": 0},
                         "startet": None, "ferdig": None, "kostnad_usd": 0.0, "feil": None}
        self._budsjett = 0.0
        self._reservert = 0.0
        self._aktive = 0
        self._uverifiserte: list[str] = []
        self._vurderinger: dict[str, dict] = {}
        self._feil: list[str] = []
        self._ikke_eskalert = 0
        self._ikke_skrevet = 0

    # --- Temporal-grensesnittet (contracts/temporal.yaml) -------------------------------

    @workflow.run
    async def run(self, inp: GjennomgangInput) -> dict:
        self._k["id"] = inp.kjoring_id
        # Kontrakten får samme ID som kjøringen (parse_kontrakt setter den), så Kjoring er gyldig fra start.
        self._k["kontrakt_id"] = inp.kjoring_id
        self._k["startet"] = workflow.now().isoformat()
        self._kjoring_id = inp.kjoring_id
        try:
            self._k["status"] = "parser"
            p = await self._steg("parse_kontrakt", data={"fil_ref": inp.fil_ref, "schema_versjon": inp.schema_versjon})
            self._k["kontrakt_id"] = p["kontrakt_id"]
            self._budsjett = float(p["budsjett_usd"])
            klausuler = p["klausuler"]
            self._k["fremdrift"] = {"klausuler": len(klausuler),
                                    "ferdige": sum(1 for k in klausuler if not k["analyser"])}
            self._k["status"] = "analyserer"
            if workflow.patched("kontraktsfakta"):
                try:
                    await self._steg("hent_kontraktsfakta")
                except ActivityError as e:
                    # Uten kontraktsfakta går gjennomgangen som før; feilen står i Kjoring.feil.
                    self._feil.append(f"kontraktsfakta: {_aarsak(e)}")

            resultater = await asyncio.gather(*(self._klausul_begrenset(k["id"]) for k in klausuler if k["analyser"]))
            funnet_begreper = sorted({b for r in resultater for b in r["begreper"]})

            f = await self._steg("fullstendighet", data={"funnet_begreper": funnet_begreper})
            for m in f["funn"]:
                if m["status"] == "uverifisert":
                    self._uverifiserte.append(m["funn_id"])
        except ActivityError as e:
            return await self._feilet(e)

        self._oppdater_feil()
        self._k["status"] = "venter_vurdering" if self._uverifiserte else "ferdig"
        if not self._uverifiserte:
            self._k["ferdig"] = workflow.now().isoformat()
        try:
            await self._steg("skriv_docx", data={"fil_ref": inp.fil_ref})
        except ActivityError as e:
            return await self._feilet(e)

        if self._uverifiserte:
            try:
                await workflow.wait_condition(
                    lambda: all(f in self._vurderinger for f in self._uverifiserte), timeout=VENT_PA_VURDERING)
            except TimeoutError:
                return dict(self._k)
            self._k["status"] = "ferdig"
            self._k["ferdig"] = workflow.now().isoformat()
            # skriv_docx lagres ikke i steg_resultat: dette kallet skriver fila på nytt uten de avviste funnene.
            await self._steg("skriv_docx", data={"fil_ref": inp.fil_ref, "vurderinger": self._vurderinger})
        return dict(self._k)

    @workflow.query
    def status(self) -> dict:
        return {**self._k, "fremdrift": dict(self._k["fremdrift"])}

    @workflow.signal
    async def advokat_vurdering(self, funn_id: str, status: str, kommentar: str | None) -> None:
        self._vurderinger[funn_id] = {"status": status, "kommentar": kommentar}

    # --- per klausul --------------------------------------------------------------------

    async def _klausul_begrenset(self, klausul_id: str) -> dict:
        await workflow.wait_condition(lambda: self._aktive < MAKS_PARALLELLE_KLAUSULER)
        if workflow.patched("parallellgrense"):
            # wait_condition slipper alle ventende løs i samme runde når én plass blir ledig,
            # så grensen må sjekkes på nytt etter oppvåkning (ellers kjørte opptil 15 samtidig).
            while self._aktive >= MAKS_PARALLELLE_KLAUSULER:
                await workflow.wait_condition(lambda: self._aktive < MAKS_PARALLELLE_KLAUSULER)
        self._aktive += 1
        try:
            return await self._klausul(klausul_id)
        except ActivityError as e:
            # Én klausul som feiler etter alle forsøk, stopper ikke kjøringen. Den står i Kjoring.feil.
            self._feil.append(f"{klausul_id}: {_aarsak(e)}")
            return {"begreper": []}
        finally:
            self._aktive -= 1
            self._k["fremdrift"]["ferdige"] += 1

    async def _klausul(self, kid: str) -> dict:
        k = await self._steg("klassifiser", kid)
        begreper: list[str] = k["begreper"]
        if not begreper:
            return {"begreper": []}
        await self._steg("finn_kandidater", kid, data={"begreper": begreper})
        valg = await self._steg("velg_ledd", kid)

        fakta = await asyncio.gather(*(self._steg("hent_fakta", kid, b) for b in begreper))
        brudd = await asyncio.gather(*(self._steg("sjekk_regler", kid, b)
                                       for b, f in zip(begreper, fakta, strict=True) if f["har_fakta"]))
        lovbrudd = [x for r in brudd for x in r["lovbrudd"]]
        playbookbrudd = [x for r in brudd for x in r["playbookbrudd"]]

        begrep = begreper[0]
        budsjettstopp = False
        if lovbrudd:                                          # regel 1
            vurdering, avgjort_av, begrep = LOVSTRID, "regel", lovbrudd[0]["begrep"]
        elif not valg["ledd_ider"] and not playbookbrudd:
            # Jev fant ingen lovledd som gjelder, og ingen regel er brutt: ingenting å vurdere.
            return {"begreper": begreper}
        else:
            v = await self._steg("vurder", kid, data={"begreper": begreper})
            if v["utfall"] == "godta":                         # regel 2
                vurdering, avgjort_av = v["vurdering"], "jev"
            elif self._har_rad("eskaler"):                     # regel 3
                e = await self._med_reservasjon("eskaler", kid)
                vurdering, avgjort_av = e["vurdering"], "opus"
            else:
                vurdering, avgjort_av, budsjettstopp = UAVGJORT, "jev", True
                self._ikke_eskalert += 1
            if playbookbrudd and vurdering != LOVSTRID:
                vurdering, avgjort_av, begrep = PLAYBOOK, "regel", playbookbrudd[0]["begrep"]
                budsjettstopp = False

        if vurdering == SAMSVAR:                               # regel 4
            return {"begreper": begreper}

        data = {"vurdering": vurdering, "avgjort_av": avgjort_av, "begrep": begrep}
        if not budsjettstopp and self._har_rad("skriv_funn"):
            await self._med_reservasjon("skriv_funn", kid, data=data)
            data["mal"] = None
        else:
            if not budsjettstopp:
                self._ikke_skrevet += 1
            data["mal"] = "budsjett"
        f = await self._steg("verifiser_sitater", kid, data=data)
        if f["status"] == "uverifisert":                       # regel 5
            self._uverifiserte.append(f["funn_id"])
        return {"begreper": begreper}

    # --- budsjett -----------------------------------------------------------------------

    def _har_rad(self, steg: str) -> bool:
        return self._k["kostnad_usd"] + self._reservert + ANSLAG_USD[steg] + RESERVE_USD <= self._budsjett

    async def _med_reservasjon(self, steg: str, kid: str, data: dict | None = None) -> dict:
        self._reservert += ANSLAG_USD[steg]
        try:
            return await self._steg(steg, kid, data=data)
        finally:
            self._reservert -= ANSLAG_USD[steg]

    # --- felles -------------------------------------------------------------------------

    async def _steg(self, navn: str, klausul_id: str | None = None, begrep: str | None = None,
                    data: dict | None = None) -> dict:
        valg = AKTIVITETSVALG[navn]
        steg = Steg(kjoring_id=self._kjoring_id, klausul_id=klausul_id, begrep=begrep,
                    tilstand=self.status(), data=data or {})
        svar = await workflow.execute_activity(
            navn, steg, result_type=dict,
            start_to_close_timeout=timedelta(seconds=valg["tidsavbrudd_s"]),
            retry_policy=RetryPolicy(maximum_attempts=valg["forsok"],
                                     non_retryable_error_types=["UgyldigInndata"]))
        self._k["kostnad_usd"] = round(self._k["kostnad_usd"] + float(svar.get("kostnad_usd") or 0.0), 6)
        return svar

    def _oppdater_feil(self) -> None:
        deler = []
        if self._ikke_eskalert or self._ikke_skrevet:
            deler.append(f"Budsjettet (${self._budsjett:.2f}) ble nådd: {self._ikke_eskalert} klausuler ble ikke "
                         f"eskalert og {self._ikke_skrevet} funn fikk ikke skrevet begrunnelse. De er uverifiserte.")
        if self._feil:
            deler.append("Klausuler som feilet: " + "; ".join(self._feil))
        self._k["feil"] = " ".join(deler) or None

    async def _feilet(self, e: ActivityError) -> dict:
        self._oppdater_feil()
        self._k["status"] = "feilet"
        self._k["feil"] = (_aarsak(e) + (" " + self._k["feil"] if self._k["feil"] else ""))
        self._k["ferdig"] = workflow.now().isoformat()
        try:
            await self._steg("skriv_docx", data={"bare_tilstand": True})
        except ActivityError:
            workflow.logger.exception("Klarte ikke å skrive sluttilstanden for en feilet kjøring")
        return dict(self._k)


def _aarsak(e: BaseException) -> str:
    c = e.cause if isinstance(e, ActivityError) and e.cause else e
    if isinstance(c, ApplicationError):
        return f"{c.type or 'Feil'}: {c.message}"
    return str(c)
