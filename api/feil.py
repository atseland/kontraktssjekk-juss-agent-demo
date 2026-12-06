"""Feil som application/problem+json (RFC 9457) og skjemaversjonen i headeren Schema-Versjon (§9)."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from schema.python.kontrakt import version as SCHEMA_VERSJON

log = logging.getLogger("api")

PROBLEM = "application/problem+json"
VERSJONSHEADER = "Schema-Versjon"
HOVEDVERSJON = SCHEMA_VERSJON.split(".")[0]


class Problem(Exception):
    """Kast denne for å svare med problem+json."""

    def __init__(self, status: int, title: str, detail: str | None = None, type_: str = "about:blank"):
        super().__init__(detail or title)
        self.status, self.title, self.detail, self.type = status, title, detail, type_


def problemsvar(status: int, title: str, detail: str | None = None, type_: str = "about:blank") -> JSONResponse:
    innhold = {"type": type_, "title": title, "status": status}
    if detail:
        innhold["detail"] = detail
    return JSONResponse(innhold, status_code=status, media_type=PROBLEM,
                        headers={VERSJONSHEADER: SCHEMA_VERSJON})


def _detalj_fra_validering(exc: RequestValidationError) -> str:
    deler = []
    for e in exc.errors():
        sted = ".".join(str(x) for x in e.get("loc", ()))
        deler.append(f"{sted}: {e.get('msg')}")
    return "; ".join(deler)


def installer(app: FastAPI) -> None:
    """Feilbehandlere og versjonsmellomvare."""

    @app.exception_handler(Problem)
    async def _problem(_: Request, exc: Problem):
        return problemsvar(exc.status, exc.title, exc.detail, exc.type)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        tittel = exc.detail if isinstance(exc.detail, str) else "Feil"
        return problemsvar(exc.status_code, tittel)

    @app.exception_handler(RequestValidationError)
    async def _validering(_: Request, exc: RequestValidationError):
        return problemsvar(422, "Ugyldig forespørsel", _detalj_fra_validering(exc))

    @app.exception_handler(Exception)
    async def _uventet(request: Request, exc: Exception):
        log.exception("Uventet feil i %s %s", request.method, request.url.path)
        return problemsvar(500, "Intern feil", type(exc).__name__)

    @app.middleware("http")
    async def _versjon(request: Request, call_next):
        # Valg (agenten, forslag): kontrakten har ingen versjonsparameter i forespørselen. Sender
        # klienten headeren Schema-Versjon med en annen hovedversjon, avvises den med 400 (§9).
        oppgitt = request.headers.get(VERSJONSHEADER)
        if oppgitt is not None and oppgitt.strip().split(".")[0] != HOVEDVERSJON:
            return problemsvar(400, "Ukjent skjemaversjon",
                               f"Klienten bruker {oppgitt.strip()}, API-et støtter {HOVEDVERSJON}.x "
                               f"({SCHEMA_VERSJON}).")
        svar = await call_next(request)
        svar.headers[VERSJONSHEADER] = SCHEMA_VERSJON
        return svar
