"""FastAPI-appen. Rutene følger contracts/api.openapi.yaml (port G1) og docs/kontrakter.md §2.

Avhengighetene (Postgres, Temporal, søk, verifier, filmappe) samles i `Avhengigheter` og lages
ved første bruk, ikke ved import. Tester lager sin egen app med `lag_app(Avhengigheter(...))`.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from ulid import ULID

from config import innstillinger

from . import lagring
from .arbeidsflyt import Arbeidsflyt, ArbeidsflytIkkeFunnet, ArbeidsflytUtilgjengelig, TemporalArbeidsflyt
from .db import Database
from .feil import SCHEMA_VERSJON, Problem, installer
from .ledd import Leddkilde, PostgresLeddkilde
from .modeller import (
    LEDD_ID_MOENSTER,
    EvalRapport,
    Fremdrift,
    Funn,
    Funnvurdering,
    Kandidat,
    Kjoring,
    KjoringStartet,
    Kontrakt,
    Ledd,
    Sokeforesporsel,
    Verifisering,
    Verifiseringsforesporsel,
)
from .sok import K_MAKS, K_STANDARD, RetrievalSok, Sokemotor

log = logging.getLogger("api")

ROT = Path(__file__).resolve().parents[1]
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TILLATTE_FILTYPER = {".docx", ".pdf"}
MAKS_FILSTORRELSE = 25 * 1024 * 1024


def _standard_verifier_fabrikk(ledd: Callable):
    from verify import lag_drifts_verifier

    return lag_drifts_verifier(ledd)


@dataclass
class Avhengigheter:
    """Alt appen snakker med utenfor seg selv. Felt som er None, lages fra config ved oppstart."""

    db: Database | None = None
    arbeidsflyt: Arbeidsflyt | None = None
    leddkilde: Leddkilde | None = None
    sokemotor: Sokemotor | None = None
    # verifier_fabrikk(ledd) -> Verifier (contracts/protocols.py). ledd(ledd_id) -> dict med Ledd-feltene.
    verifier_fabrikk: Callable = field(default=_standard_verifier_fabrikk)
    filmappe: Path = field(default_factory=lambda: ROT / ".data" / "filer")

    def fyll_ut(self) -> Avhengigheter:
        t = innstillinger()["tjenester"]
        if self.db is None:
            self.db = Database(t["postgres_url"])
        if self.arbeidsflyt is None:
            self.arbeidsflyt = TemporalArbeidsflyt(t["temporal_adresse"], t["temporal_navnerom"], t["temporal_koe"])
        if self.leddkilde is None:
            self.leddkilde = PostgresLeddkilde(self.db)
        if self.sokemotor is None:
            self.sokemotor = RetrievalSok()
        return self


def _avh(request: Request) -> Avhengigheter:
    return request.app.state.avhengigheter


Avh = Annotated[Avhengigheter, Depends(_avh)]


def _liste(verdi: str | None) -> list[str] | None:
    """?status=verifisert,uverifisert gir flere verdier. Tom eller utelatt gir ingen filter."""
    if not verdi:
        return None
    return [v.strip() for v in verdi.split(",") if v.strip()] or None


def _kjoring(rad: dict, fremdrift: Fremdrift) -> Kjoring:
    # Kontrakten får kjøringens ID (review.med_kontrakt_id). Før parse er ferdig er kolonnen NULL,
    # og da er kjøringens ID likevel riktig verdi (forslag 002 ble avvist).
    return Kjoring(id=rad["id"], kontrakt_id=rad["kontrakt_id"] or rad["id"], status=rad["status"], fremdrift=fremdrift,
                   startet=rad["startet"], ferdig=rad["ferdig"], kostnad_usd=float(rad["kostnad_usd"] or 0),
                   feil=rad["feil"])


async def _fremdrift(avh: Avhengigheter, conn, rad: dict) -> Fremdrift:
    """Fremdrift fra query `status` mot workflowen. Uten svar: tall fra Postgres."""
    if rad["status"] not in ("ferdig", "feilet"):
        svar = await avh.arbeidsflyt.status(rad["id"])
        if svar and isinstance(svar.get("fremdrift"), dict):
            try:
                return Fremdrift.model_validate(svar["fremdrift"])
            except ValueError:
                log.warning("Ugyldig fremdrift i query-svaret for %s: %r", rad["id"], svar["fremdrift"])
    n = await lagring.antall_klausuler(conn, rad["kontrakt_id"])
    return Fremdrift(klausuler=n, ferdige=n if rad["status"] in ("ferdig", "venter_vurdering") else 0)


def lag_app(avhengigheter: Avhengigheter | None = None) -> FastAPI:
    avh_mal = avhengigheter or Avhengigheter()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        avh = avh_mal.fyll_ut()
        app.state.avhengigheter = avh
        await avh.db.aapne()
        try:
            yield
        finally:
            await avh.db.lukk()

    app = FastAPI(title="Kontraktssjekk API", version=SCHEMA_VERSJON, lifespan=lifespan,
                  separate_input_output_schemas=False)
    installer(app)

    @app.post("/kontrakter", operation_id="start_gjennomgang", status_code=202, response_model=KjoringStartet)
    async def start_gjennomgang(avh: Avh, fil: Annotated[UploadFile, File()]):
        filnavn = Path(fil.filename or "").name
        if not filnavn or Path(filnavn).suffix.lower() not in TILLATTE_FILTYPER:
            raise Problem(415, "Ukjent filtype", "Last opp en .docx- eller .pdf-fil.")
        innhold = await fil.read(MAKS_FILSTORRELSE + 1)
        if len(innhold) > MAKS_FILSTORRELSE:
            raise Problem(413, "Fila er for stor", f"Maks {MAKS_FILSTORRELSE // (1024 * 1024)} MB.")
        if not innhold:
            raise Problem(400, "Fila er tom")

        kjoring_id = str(ULID())
        mappe = avh.filmappe / kjoring_id
        mappe.mkdir(parents=True, exist_ok=False)
        sti = (mappe / filnavn).resolve()
        sti.write_bytes(innhold)

        async with avh.db.forbindelse() as conn:
            await lagring.opprett_kjoring(conn, kjoring_id)
        try:
            await avh.arbeidsflyt.start(kjoring_id, str(sti), SCHEMA_VERSJON)
        except ArbeidsflytUtilgjengelig as e:
            async with avh.db.forbindelse() as conn:
                await lagring.marker_feilet(conn, kjoring_id, f"Arbeidsflyten startet ikke: {e}")
            raise Problem(503, "Arbeidsflyten kunne ikke startes", str(e)) from e
        return KjoringStartet(kjoring_id=kjoring_id)

    @app.get("/kjoringer", operation_id="list_kjoringer", response_model=list[Kjoring],
             response_model_exclude_none=True)
    async def list_kjoringer(avh: Avh, grense: Annotated[int, Query(ge=1, le=100)] = 20):
        async with avh.db.forbindelse() as conn:
            rader = await lagring.list_kjoringer(conn, grense)
            return [_kjoring(rad, await _fremdrift(avh, conn, rad)) for rad in rader]

    @app.get("/kjoringer/{id}", operation_id="hent_kjoring", response_model=Kjoring, response_model_exclude_none=True)
    async def hent_kjoring(id: str, avh: Avh):
        async with avh.db.forbindelse() as conn:
            rad = await lagring.hent_kjoring(conn, id)
            if rad is None:
                raise Problem(404, "Fant ikke kjøringen", id)
            return _kjoring(rad, await _fremdrift(avh, conn, rad))

    @app.get("/kjoringer/{id}/funn", operation_id="list_funn", response_model=list[Funn],
             response_model_exclude_none=True)
    async def list_funn(id: str, avh: Avh, status: str | None = None, alvorlighet: str | None = None):
        async with avh.db.forbindelse() as conn:
            if await lagring.hent_kjoring(conn, id) is None:
                raise Problem(404, "Fant ikke kjøringen", id)
            return await lagring.list_funn(conn, id, _liste(status), _liste(alvorlighet))

    @app.get("/kjoringer/{id}/kontrakt", operation_id="hent_kontrakt", response_model=Kontrakt,
             response_model_exclude_none=True)
    async def hent_kontrakt(id: str, avh: Avh):
        async with avh.db.forbindelse() as conn:
            rad = await lagring.hent_kjoring(conn, id)
            if rad is None:
                raise Problem(404, "Fant ikke kjøringen", id)
            kontrakt = await lagring.hent_kontrakt(conn, rad["kontrakt_id"]) if rad["kontrakt_id"] else None
        if kontrakt is None:
            raise Problem(409, "Kontrakten er ikke lest inn ennå", f"Kjøringen har status {rad['status']}.")
        return kontrakt

    @app.get("/kjoringer/{id}/docx", operation_id="hent_docx", response_class=FileResponse,
             responses={200: {"description": "Word-fil med kommentarer",
                              "content": {DOCX: {"schema": {"type": "string", "format": "binary"}}}},
                        409: {"description": "Kjøringen er ikke ferdig"}})
    async def hent_docx(id: str, avh: Avh):
        async with avh.db.forbindelse() as conn:
            rad = await lagring.hent_kjoring(conn, id)
            if rad is None:
                raise Problem(404, "Fant ikke kjøringen", id)
            if rad["status"] != "ferdig":
                raise Problem(409, "Kjøringen er ikke ferdig", f"Status er {rad['status']}.")
            ref = await lagring.hent_docx_ref(conn, id)
        sti = Path(ref) if ref else None
        if sti is not None and not sti.is_absolute():
            sti = ROT / sti
        if sti is None or not lagring.er_docx(sti):
            raise Problem(404, "Fant ikke .docx-fila", "skriv_docx har ikke lagret noen fil for kjøringen.")
        return FileResponse(sti, media_type=DOCX, filename=f"kontraktssjekk-{id}.docx")

    @app.patch("/funn/{id}", operation_id="vurder_funn", response_model=Funn, response_model_exclude_none=True)
    async def vurder_funn(id: str, vurdering: Funnvurdering, avh: Avh):
        async with avh.db.forbindelse() as conn:
            kjoring_id = await lagring.oppdater_funnstatus(conn, id, vurdering.status)
            if kjoring_id is None:
                raise Problem(404, "Fant ikke funnet", id)
            try:
                await avh.arbeidsflyt.send_vurdering(kjoring_id, id, vurdering.status, vurdering.kommentar)
            except ArbeidsflytIkkeFunnet:
                # Workflowen er avsluttet: vurderingen lagres likevel, den venter ikke på signalet.
                log.info("Workflow %s finnes ikke lenger; vurderingen av %s er bare lagret", kjoring_id, id)
            except ArbeidsflytUtilgjengelig as e:
                # Unntaket ruller tilbake oppdateringen, så Postgres og workflowen ikke spriker.
                raise Problem(503, "Vurderingen kunne ikke sendes til arbeidsflyten", str(e)) from e
            return await lagring.hent_funn(conn, id)

    @app.get("/ledd", operation_id="hent_ledd", response_model=Ledd, response_model_exclude_none=True)
    async def hent_ledd(avh: Avh, ledd_id: str = Query(pattern=LEDD_ID_MOENSTER)):
        ledd = await avh.leddkilde.hent(ledd_id)
        if ledd is None:
            raise Problem(404, "Fant ikke leddet", ledd_id)
        return ledd

    @app.post("/sok", operation_id="sok_i_loven", response_model=list[Kandidat], response_model_exclude_none=True,
              openapi_extra={"x-lesende": True})
    async def sok_i_loven(foresporsel: Sokeforesporsel, avh: Avh):
        if not foresporsel.tekst.strip():
            raise Problem(400, "Søketeksten er tom")
        k = K_STANDARD if foresporsel.k is None else foresporsel.k
        if not 1 <= k <= K_MAKS:
            raise Problem(400, "Ugyldig k", f"k må være mellom 1 og {K_MAKS}.")
        try:
            return await avh.sokemotor.sok(foresporsel.tekst, foresporsel.lover or None, k)
        except Exception as e:
            log.exception("Søket feilet")
            raise Problem(502, "Søket feilet", type(e).__name__) from e

    @app.post("/verifiser", operation_id="verifiser", response_model=list[Verifisering],
              response_model_exclude_none=True, openapi_extra={"x-lesende": True})
    async def verifiser(foresporsel: Verifiseringsforesporsel, avh: Avh):
        ledd = await avh.leddkilde.hent_mange(sorted({p.ledd_id for p in foresporsel.pastander}))
        # verify/ validerer mot schema.Ledd (extra=forbid), så bare kontraktens felt sendes.
        kontraktfelt = {"id", "lov_id", "lov_kort", "paragraf", "ledd_nr", "tekst", "url", "begreper"}

        def slaa_opp(ledd_id: str) -> dict:
            if ledd_id not in ledd:
                raise LookupError(ledd_id)
            return ledd[ledd_id].model_dump(include=kontraktfelt, exclude_none=True)

        def kjor() -> list[dict]:
            verifier = avh.verifier_fabrikk(slaa_opp)
            ut = []
            for p in foresporsel.pastander:
                # Valg (agenten, forslag): uten sitat er hele leddet sitatet. Da avgjør bare Jev
                # om leddet støtter påstanden. Finnes ikke leddet, blir det uverifisert.
                tekst = p.sitat if p.sitat and p.sitat.strip() else (ledd[p.ledd_id].tekst if p.ledd_id in ledd
                                                                      else p.tekst)
                v = verifier.verifiser({"ledd_id": p.ledd_id, "tekst": tekst}, p.tekst)
                ut.append(v.model_dump(mode="json") if hasattr(v, "model_dump") else dict(v))
            return ut

        try:
            return await run_in_threadpool(kjor)
        except Exception as e:
            log.exception("Verifiseringen feilet")
            raise Problem(502, "Verifiseringen feilet", type(e).__name__) from e

    @app.get("/eval/siste", operation_id="hent_eval", response_model=EvalRapport, response_model_exclude_none=True)
    async def hent_eval(avh: Avh):
        async with avh.db.forbindelse() as conn:
            rapport = await lagring.siste_eval(conn)
        if rapport is None:
            raise Problem(404, "Ingen eval-rapport ennå")
        return rapport

    _feil_i_openapi(app)
    return app


PROBLEM_SKJEMA = {
    "type": "object",
    "required": ["title", "status"],
    "properties": {"type": {"type": "string"}, "title": {"type": "string"},
                   "status": {"type": "integer"}, "detail": {"type": "string"}},
}


def _feil_i_openapi(app: FastAPI) -> None:
    """Dokumenter feil som i kontrakten: application/problem+json under `default` (og 409 for docx),
    i stedet for FastAPI sin 422 med HTTPValidationError."""
    standard = app.openapi

    def openapi() -> dict:
        if app.openapi_schema:
            return app.openapi_schema
        spec = standard()
        feil = {"description": "Feil (RFC 9457)",
                "content": {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}}
        for ops in spec["paths"].values():
            for op in ops.values():
                svar = op.setdefault("responses", {})
                svar.pop("422", None)
                for kode in list(svar):
                    if not kode.startswith("2"):
                        svar[kode] = {**feil, "description": svar[kode].get("description", feil["description"])}
                svar["default"] = feil
        skjemaer = spec.setdefault("components", {}).setdefault("schemas", {})
        skjemaer.pop("HTTPValidationError", None)
        skjemaer.pop("ValidationError", None)
        skjemaer["Problem"] = PROBLEM_SKJEMA
        app.openapi_schema = spec
        return spec

    app.openapi = openapi
