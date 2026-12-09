# GENERERT av scripts/generer-schema fra ontology/kontraktsjuss.linkml.yaml. Ikke rediger.
# kontrakt-sha256: eb5a9d42d417c2dd132d97630ee987df39125b36cfecb0048463c67e3bfc963f
from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    Union
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "0.1.0"


class ConfiguredBaseModel(BaseModel):
    model_config = ConfigDict(
        serialize_by_alias = True,
        validate_by_name = True,
        validate_assignment = True,
        validate_default = True,
        extra = "forbid",
        arbitrary_types_allowed = True,
        use_enum_values = True,
        strict = False,
    )





class LinkMLMeta(RootModel):
    root: dict[str, Any] = {}
    model_config = ConfigDict(frozen=True)

    def __getattr__(self, key:str):
        return getattr(self.root, key)

    def __getitem__(self, key:str):
        return self.root[key]

    def __setitem__(self, key:str, value):
        self.root[key] = value

    def __contains__(self, key:str) -> bool:
        return key in self.root


linkml_meta = LinkMLMeta({'default_prefix': 'kj',
     'default_range': 'string',
     'description': 'Domeneontologien. Begrepene (SKOS) styrer klassifisering, søk '
                    'og fullstendighetssjekk. Fakta-klassene er det llm/ henter ut '
                    'av en klausul per begrep, og det verify/ sjekker reglene mot '
                    '(SHACL). Strukturtypene (Klausul, Ledd, Funn …) står i '
                    'contracts/schema.linkml.yaml. Lovhenvisningene er kontrollert '
                    'mot Lovdata 2026-12-04. Aliasene dekker både lovens nynorsk '
                    'og bokmålsformene som brukes i kontrakter og hos '
                    'Boligtvistnemnda (overtagelse, førbefaring …).',
     'id': 'https://juss-demo.local/kj',
     'imports': ['linkml:types'],
     'license': 'CC-BY-4.0',
     'name': 'kontraktsjuss',
     'prefixes': {'buofl': {'prefix_prefix': 'buofl',
                            'prefix_reference': 'https://lovdata.no/lov/1997-06-13-43/'},
                  'kj': {'prefix_prefix': 'kj',
                         'prefix_reference': 'https://juss-demo.local/kj/'},
                  'linkml': {'prefix_prefix': 'linkml',
                             'prefix_reference': 'https://w3id.org/linkml/'},
                  'skos': {'prefix_prefix': 'skos',
                           'prefix_reference': 'http://www.w3.org/2004/02/skos/core#'}},
     'source_file': 'ontology/kontraktsjuss.linkml.yaml',
     'title': 'Begreper og fakta for gjennomgang av kontrakter etter '
              'bustadoppføringslova',
     'types': {'BegrepId': {'from_schema': 'https://juss-demo.local/kj',
                            'name': 'BegrepId',
                            'pattern': '^kj:[A-Z][A-Za-z]+$',
                            'typeof': 'string'},
               'KlausulId': {'from_schema': 'https://juss-demo.local/kj',
                             'name': 'KlausulId',
                             'pattern': '^[0-7][0-9A-HJKMNP-TV-Z]{25}/\\d+(\\.\\d+)*$',
                             'typeof': 'string'}}} )

class Mulktgrunnlag(str, Enum):
    samla_vederlag = "samla_vederlag"
    """
    Hele det avtalte vederlaget (buofl § 18 andre ledd)
    """
    del_av_vederlag = "del_av_vederlag"
    """
    Bare en del, f.eks. uten tomt eller tilvalg
    """
    fast_belop = "fast_belop"
    """
    Et fast kronebeløp per dag
    """


class Begrep(str, Enum):
    Garanti_for_oppfylling = "Garanti"
    Forskuddsbetaling = "Forskudd"
    Betaling_og_forfall_av_vederlag = "Betaling"
    Overtakelse_overtakelsesforretning_og_ettårsbefaring = "Overtakelse"
    Avtalt_ferdigstillelse = "Frist"
    Dagmulkt_ved_forsinkelse = "Dagmulkt"
    Erstatning_og_ansvarsbegrensning = "Erstatning"
    Mangler_og_reklamasjon = "Mangel"
    Tilbakeholdsrett = "Tilbakehold"
    Endringer_og_tilleggsarbeid = "Endring"
    Prisstigning_og_indeksregulering = "Prisstigning"
    Prisoverslag = "Prisoverslag"
    Avbestilling = "Avbestilling"
    Vilkår_dårligere_for_forbrukeren = "Ufravikelighet"



class Fakta(ConfiguredBaseModel):
    """
    Det llm/ henter ut av én klausul for ett begrep. Felt som klausulen ikke regulerer, er tomme.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://juss-demo.local/kj'})

    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class DagmulktFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    sats_promille: Optional[float] = Field(default=None, description="""Dagmulkt per dag i promille av grunnlaget""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta']} })
    grunnlag: Optional[Mulktgrunnlag] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta']} })
    maks_dager: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta']} })
    fast_belop_kr: Optional[float] = Field(default=None, description="""Dagmulkt som fast kronebeløp per dag""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta']} })
    utelukker_erstatning: Optional[bool] = Field(default=None, description="""Klausulen sier at dagmulkt er eneste sanksjon ved forsinkelse""", json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta']} })
    vederlag_kr: Optional[float] = Field(default=None, description="""Avtalt vederlag i kroner, hvis klausulen eller kontrakten oppgir det. Trengs for grensene som avhenger av vederlaget.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta', 'GarantiFakta']} })
    omfatter_rett_til_grunn: Optional[bool] = Field(default=None, description="""Avtalen omfatter rett til grunn (buofl § 1 første ledd bokstav b). Gir andre minstegrenser i §§ 12 og 18.""", json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta', 'GarantiFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class GarantiFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    prosent_for_overtakelse: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['GarantiFakta']} })
    prosent_etter_overtakelse: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['GarantiFakta', 'ForskuddFakta']} })
    ar_etter_overtakelse: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['GarantiFakta']} })
    stilles_naar: Optional[str] = Field(default=None, description="""Når garantien skal stilles, med klausulens ord""", json_schema_extra = { "linkml_meta": {'domain_of': ['GarantiFakta']} })
    garantiform: Optional[str] = Field(default=None, description="""F.eks. selvskyldnergaranti fra bank eller depositum""", json_schema_extra = { "linkml_meta": {'domain_of': ['GarantiFakta']} })
    vederlag_kr: Optional[float] = Field(default=None, description="""Avtalt vederlag i kroner, hvis klausulen eller kontrakten oppgir det. Trengs for grensene som avhenger av vederlaget.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta', 'GarantiFakta']} })
    omfatter_rett_til_grunn: Optional[bool] = Field(default=None, description="""Avtalen omfatter rett til grunn (buofl § 1 første ledd bokstav b). Gir andre minstegrenser i §§ 12 og 18.""", json_schema_extra = { "linkml_meta": {'domain_of': ['DagmulktFakta', 'GarantiFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class ForskuddFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    forskudd_kreves: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ForskuddFakta']} })
    prosent_etter_overtakelse: Optional[float] = Field(default=None, description="""Andel av vederlaget som først forfaller ved overtakelse""", ge=0, le=100, json_schema_extra = { "linkml_meta": {'domain_of': ['GarantiFakta', 'ForskuddFakta']} })
    sikkerhet_for_forskudd: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ForskuddFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class BetalingFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    forfall: Optional[str] = Field(default=None, description="""Når sluttoppgjøret forfaller, med klausulens ord""", json_schema_extra = { "linkml_meta": {'domain_of': ['BetalingFakta']} })
    krever_betaling_for_overtakelse: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['BetalingFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class OvertakelseFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    varsel_dager: Optional[int] = Field(default=None, description="""Dager varsel ved innkalling til overtakelsesforretning (buofl § 15 første ledd)""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['OvertakelseFakta']} })
    overtakelse_ved_innflytting: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['OvertakelseFakta']} })
    kan_nekte_ved_mangler: Optional[bool] = Field(default=None, description="""Om forbrukeren kan nekte overtakelse ved mangler som gir rimelig grunn""", json_schema_extra = { "linkml_meta": {'domain_of': ['OvertakelseFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class MangelFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    reklamasjonsfrist_ar: Optional[float] = Field(default=None, description="""Absolutt frist i år etter overtakelsen for å gjøre en mangel gjeldende (buofl § 30 første ledd). Ikke en frist regnet fra når mangelen ble oppdaget.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['MangelFakta']} })
    krever_skriftlig_reklamasjon: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MangelFakta']} })
    selges_som_den_er: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MangelFakta']} })
    fraskriver_mangler: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MangelFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class ErstatningFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    ansvarstak_kr: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ErstatningFakta']} })
    ansvarstak_prosent: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ErstatningFakta']} })
    fraskriver_tingskade: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ErstatningFakta']} })
    fraskriver_indirekte_tap: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ErstatningFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class TilbakeholdFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    tilbakehold_forbudt: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TilbakeholdFakta']} })
    maks_tilbakehold_kr: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['TilbakeholdFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class EndringFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    grense_prosent: Optional[float] = Field(default=None, description="""Endringer over denne andelen av vederlaget kan ikke kreves""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['EndringFakta']} })
    krever_skriftlig: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['EndringFakta']} })
    entreprenor_kan_endre_ensidig: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['EndringFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class PrisstigningFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    prisstigning_tillatt: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PrisstigningFakta']} })
    indeks: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PrisstigningFakta']} })
    tak_prosent: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['PrisstigningFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class PrisoverslagFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    er_prisoverslag: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PrisoverslagFakta']} })
    maks_overskridelse_prosent: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['PrisoverslagFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


class AvbestillingFakta(Fakta):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kj'})

    gebyr_prosent: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['AvbestillingFakta']} })
    gebyr_fast_kr: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['AvbestillingFakta']} })
    avbestilling_utelukket: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AvbestillingFakta']} })
    klausul_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })
    sitat: str = Field(default=..., description="""Ordrett tekst fra klausulen som faktaene er hentet fra. verify/ sjekker at den finnes i klausulen.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Fakta']} })

    @field_validator('klausul_id')
    def pattern_klausul_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid klausul_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid klausul_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begrep')
    def pattern_begrep(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begrep format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begrep format: {v}"
            raise ValueError(err_msg)
        return v


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Fakta.model_rebuild()
DagmulktFakta.model_rebuild()
GarantiFakta.model_rebuild()
ForskuddFakta.model_rebuild()
BetalingFakta.model_rebuild()
OvertakelseFakta.model_rebuild()
MangelFakta.model_rebuild()
ErstatningFakta.model_rebuild()
TilbakeholdFakta.model_rebuild()
EndringFakta.model_rebuild()
PrisstigningFakta.model_rebuild()
PrisoverslagFakta.model_rebuild()
AvbestillingFakta.model_rebuild()
