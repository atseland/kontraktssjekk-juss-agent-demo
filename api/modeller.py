"""Svar- og forespørselstypene til REST-API-et.

Navnene og de påkrevde feltene speiler `components/schemas` i contracts/api.openapi.yaml
(port G1). De genererte typene i schema/python brukes ikke direkte her: de har
`extra="forbid"` og LinkML-metadata i JSON-skjemaet, og `GET /ledd` trenger tilleggsfelt
(nabo-ledd og henvisninger). Kontrakten tillater flere felt, men ikke flere påkrevde.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

LEDD_ID_MOENSTER = r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$"
REGEL_ID_MOENSTER = r"^[RP]-[A-Z]+-\d{2}$"
BEGREP_ID_MOENSTER = r"^kj:[A-Z][A-Za-z]+$"


class _Modell(BaseModel):
    model_config = ConfigDict(extra="ignore")


# --- Kjøring og funn ---------------------------------------------------------------------------

class KjoringStartet(_Modell):
    kjoring_id: str


class Fremdrift(_Modell):
    klausuler: int = Field(ge=0)
    ferdige: int = Field(ge=0)


class Kjoring(_Modell):
    id: str
    kontrakt_id: str
    status: Literal["mottatt", "parser", "analyserer", "venter_vurdering", "ferdig", "feilet"]
    fremdrift: Fremdrift
    startet: datetime
    ferdig: datetime | None = None
    kostnad_usd: float
    feil: str | None = None


class Sannsynlighet(_Modell):
    alternativ: str
    sannsynlighet: float = Field(ge=0, le=1)


class Beslutning(_Modell):
    type: Literal["KLASSIFISER_BEGREP", "VELG_LEDD", "VURDER_SAMSVAR", "STOTTER_PASTAND", "REGULERER_BEGREP"]
    valgt: Any = None
    sannsynligheter: list[Sannsynlighet] | None = None
    konfidens: float = Field(ge=0, le=1)
    utfall: Literal["godta", "eskaler", "avsta"]
    terskel: float = Field(ge=0, le=1)
    modell: str
    latens_ms: int | None = None


class Verifisering(_Modell):
    ordrett: bool
    stotter: Beslutning
    status: Literal["verifisert", "uverifisert"]


class Sitat(_Modell):
    ledd_id: str = Field(pattern=LEDD_ID_MOENSTER)
    tekst: str = Field(min_length=1)
    verifisering: Verifisering | None = None


class Regelbrudd(_Modell):
    regel_id: str = Field(pattern=REGEL_ID_MOENSTER)
    begrep: str = Field(pattern=BEGREP_ID_MOENSTER)
    felt: str
    verdi: Any = None
    krav: str
    ledd_id: str | None = Field(default=None, pattern=LEDD_ID_MOENSTER)


class Funn(_Modell):
    id: str
    kjoring_id: str
    klausul_id: str | None = None
    type: Literal["strid", "avvik", "mangel"]
    begrep: str
    vurdering: Literal["SAMSVAR", "STRIDER_MOT_LOV", "AVVIK_PLAYBOOK", "KAN_IKKE_AVGJORES"]
    alvorlighet: Literal["hoy", "middels", "lav"]
    begrunnelse: str
    forslag_tekst: str | None = None
    sitater: list[Sitat] | None = None
    regelbrudd: list[Regelbrudd] | None = None
    avgjort_av: Literal["regel", "jev", "opus"]
    status: Literal["verifisert", "uverifisert", "godkjent", "avvist"]


class Funnvurdering(_Modell):
    status: Literal["godkjent", "avvist"]
    kommentar: str | None = None


# --- Kontrakt ----------------------------------------------------------------------------------

class Anker(_Modell):
    fra_avsnitt: int
    til_avsnitt: int


class Klausul(_Modell):
    id: str
    nummer: str
    overskrift: str | None = None
    tekst: str
    sti: list[str] | None = None
    anker: Anker


class Kontrakt(_Modell):
    id: str
    filnavn: str
    sha256: str
    type: str
    klausuler: list[Klausul] | None = None


# --- Lovtekst og søk ---------------------------------------------------------------------------

class Naboledd(_Modell):
    """Tillegg til kontrakten: et annet ledd i samme paragraf."""

    id: str
    ledd_nr: int
    tekst: str


class Henvisning(_Modell):
    """Tillegg til kontrakten: en henvisning til eller fra leddet (tabellen henvisning).

    retning «ut»: leddet henviser til `til`. «inn»: `fra` henviser til leddet eller paragrafen.
    """

    fra: str
    til: str
    til_type: str
    type: str
    kilde: str
    sikkerhet: float
    retning: Literal["ut", "inn"]


class Ledd(_Modell):
    id: str = Field(pattern=LEDD_ID_MOENSTER)
    lov_id: str
    lov_kort: str
    paragraf: str
    ledd_nr: int
    tekst: str
    url: str
    begreper: list[str] | None = None
    # Tillegg (bare i GET /ledd): paragraftittel, nabo-ledd og henvisninger.
    paragraf_tittel: str | None = None
    nabo_ledd: list[Naboledd] | None = None
    henvisninger: list[Henvisning] | None = None


class Kandidat(_Modell):
    ledd: Ledd
    kilder: list[Literal["begrep", "bm25", "knn", "graf"]]
    score: float
    graf_sti: list[str] | None = None


class Sokeforesporsel(_Modell):
    tekst: str
    lover: list[str] | None = None
    k: int | None = None


class VerifiserPastand(_Modell):
    tekst: str = Field(min_length=1)
    ledd_id: str = Field(pattern=LEDD_ID_MOENSTER)
    sitat: str | None = None


class Verifiseringsforesporsel(_Modell):
    pastander: list[VerifiserPastand] = Field(min_length=1)


# --- Eval --------------------------------------------------------------------------------------

class StegMaal(_Modell):
    steg: str
    presisjon: float
    dekning: float


class EvalRapport(_Modell):
    kjort: datetime
    kontrakter: int
    plantede_feil: int
    funnet: int
    falske_alarmer: int
    feil_henvisninger_per_100: float
    eskaleringsandel: float
    kostnad_per_kontrakt_usd: float
    tid_per_kontrakt_s: float
    per_steg: list[StegMaal] | None = None
