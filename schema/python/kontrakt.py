# GENERERT av scripts/generer-schema fra contracts/schema.linkml.yaml. Ikke rediger.
# kontrakt-sha256: 0cf51898720d3548d1a59730d801f6cb4598a9db5fff8f5b1f8c97daf20e61e6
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
version = "1.1.0"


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
     'id': 'https://juss-demo.local/kontrakter',
     'imports': ['linkml:types'],
     'name': 'kontrakter',
     'prefixes': {'kj': {'prefix_prefix': 'kj',
                         'prefix_reference': 'https://juss-demo.local/kontrakter/'},
                  'linkml': {'prefix_prefix': 'linkml',
                             'prefix_reference': 'https://w3id.org/linkml/'}},
     'source_file': 'contracts/schema.linkml.yaml',
     'types': {'BegrepId': {'from_schema': 'https://juss-demo.local/kontrakter',
                            'name': 'BegrepId',
                            'pattern': '^kj:[A-Z][A-Za-z]+$',
                            'typeof': 'string'},
               'KlausulId': {'from_schema': 'https://juss-demo.local/kontrakter',
                             'name': 'KlausulId',
                             'pattern': '^[0-7][0-9A-HJKMNP-TV-Z]{25}/\\d+(\\.\\d+)*$',
                             'typeof': 'string'},
               'LeddId': {'from_schema': 'https://juss-demo.local/kontrakter',
                          'name': 'LeddId',
                          'pattern': '^LOV-\\d{4}-\\d{2}-\\d{2}-\\d+/§\\d+(-\\d+)?[a-z]?/\\d+$',
                          'typeof': 'string'},
               'LovId': {'from_schema': 'https://juss-demo.local/kontrakter',
                         'name': 'LovId',
                         'pattern': '^LOV-\\d{4}-\\d{2}-\\d{2}-\\d+$',
                         'typeof': 'string'},
               'RegelId': {'from_schema': 'https://juss-demo.local/kontrakter',
                           'name': 'RegelId',
                           'pattern': '^[RP]-[A-Z]+-\\d{2}$',
                           'typeof': 'string'},
               'Ulid': {'from_schema': 'https://juss-demo.local/kontrakter',
                        'name': 'Ulid',
                        'pattern': '^[0-7][0-9A-HJKMNP-TV-Z]{25}$',
                        'typeof': 'string'}}} )

class Kontraktstype(str, Enum):
    buofl_oppforing = "buofl_oppforing"


class Treffkilde(str, Enum):
    begrep = "begrep"
    bm25 = "bm25"
    knn = "knn"
    graf = "graf"


class Beslutningstype(str, Enum):
    KLASSIFISER_BEGREP = "KLASSIFISER_BEGREP"
    VELG_LEDD = "VELG_LEDD"
    VURDER_SAMSVAR = "VURDER_SAMSVAR"
    STOTTER_PASTAND = "STOTTER_PASTAND"
    REGULERER_BEGREP = "REGULERER_BEGREP"


class Utfall(str, Enum):
    godta = "godta"
    eskaler = "eskaler"
    avsta = "avsta"


class Vurdering(str, Enum):
    SAMSVAR = "SAMSVAR"
    STRIDER_MOT_LOV = "STRIDER_MOT_LOV"
    AVVIK_PLAYBOOK = "AVVIK_PLAYBOOK"
    KAN_IKKE_AVGJORES = "KAN_IKKE_AVGJORES"


class Funntype(str, Enum):
    strid = "strid"
    avvik = "avvik"
    mangel = "mangel"


class Omfang(str, Enum):
    """
    Om kontrakten hører under buofl (§ 1). Modellens vurdering; uavklart når grunnlaget ikke holder.
    """
    innenfor = "innenfor"
    utenfor = "utenfor"
    uavklart = "uavklart"


class Alvorlighet(str, Enum):
    hoy = "hoy"
    middels = "middels"
    lav = "lav"


class AvgjortAv(str, Enum):
    regel = "regel"
    jev = "jev"
    opus = "opus"


class Funnstatus(str, Enum):
    verifisert = "verifisert"
    uverifisert = "uverifisert"
    godkjent = "godkjent"
    avvist = "avvist"


class Verifiseringsstatus(str, Enum):
    verifisert = "verifisert"
    uverifisert = "uverifisert"


class Kjoringsstatus(str, Enum):
    mottatt = "mottatt"
    parser = "parser"
    analyserer = "analyserer"
    venter_vurdering = "venter_vurdering"
    ferdig = "ferdig"
    feilet = "feilet"



class Ledd(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    lov_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd']} })
    lov_kort: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd']} })
    paragraf: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd']} })
    ledd_nr: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd']} })
    tekst: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })
    url: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd']} })
    begreper: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('lov_id')
    def pattern_lov_id(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid lov_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid lov_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('begreper')
    def pattern_begreper(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid begreper format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid begreper format: {v}"
            raise ValueError(err_msg)
        return v


class Begrep(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    pref_label: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Begrep']} })
    alt_labels: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Begrep']} })
    bredere: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Begrep']} })
    pakrevd_i: Optional[list[Kontraktstype]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Begrep']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('bredere')
    def pattern_bredere(cls, v):
        pattern=re.compile(r"^kj:[A-Z][A-Za-z]+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid bredere format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid bredere format: {v}"
            raise ValueError(err_msg)
        return v


class Anker(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    fra_avsnitt: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Anker']} })
    til_avsnitt: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Anker']} })


class Klausul(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    nummer: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Klausul']} })
    overskrift: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Klausul']} })
    tekst: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })
    sti: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Klausul']} })
    anker: Anker = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Klausul']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}/\d+(\.\d+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class Kontrakt(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    filnavn: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt']} })
    type: Kontraktstype = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt', 'Beslutning', 'Funn']} })
    klausuler: Optional[list[Klausul]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt', 'Fremdrift']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class Kandidat(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    ledd: Ledd = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kandidat']} })
    kilder: list[Treffkilde] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kandidat']} })
    score: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kandidat']} })
    graf_sti: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kandidat']} })

    @field_validator('graf_sti')
    def pattern_graf_sti(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid graf_sti format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid graf_sti format: {v}"
            raise ValueError(err_msg)
        return v


class Sannsynlighet(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    alternativ: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Sannsynlighet']} })
    sannsynlighet: float = Field(default=..., ge=0, le=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Sannsynlighet']} })


class Beslutning(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    type: Beslutningstype = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt', 'Beslutning', 'Funn']} })
    valgt: Optional[Any] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })
    sannsynligheter: Optional[list[Sannsynlighet]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })
    konfidens: float = Field(default=..., ge=0, le=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })
    utfall: Utfall = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })
    terskel: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })
    modell: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })
    latens_ms: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Beslutning']} })


class Regelbrudd(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    regel_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Funn', 'Playbookregel']} })
    felt: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Feltsitat', 'Betingelse']} })
    verdi: Optional[Any] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Betingelse']} })
    krav: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd']} })
    ledd_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Sitat', 'VerifiserPastand']} })

    @field_validator('regel_id')
    def pattern_regel_id(cls, v):
        pattern=re.compile(r"^[RP]-[A-Z]+-\d{2}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid regel_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid regel_id format: {v}"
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

    @field_validator('ledd_id')
    def pattern_ledd_id(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledd_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledd_id format: {v}"
            raise ValueError(err_msg)
        return v


class Feltsitat(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    felt: str = Field(default=..., description="""Feltet i Kontraktsfakta sitatet støtter""", json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Feltsitat', 'Betingelse']} })
    tekst: str = Field(default=..., description="""Ordrett tekst fra kontrakten""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })


class Kontraktsfakta(ConfiguredBaseModel):
    """
    Fakta om hele kontrakten, hentet én gang per kjøring. Tomme felt er ukjente. Et felt brukes bare når et Feltsitat for det finnes ordrett i kontrakten.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    kontrakt_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta', 'Kjoring']} })
    vederlag_kr: Optional[float] = Field(default=None, description="""Samlet avtalt vederlag i kroner""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta']} })
    omfatter_rett_til_grunn: Optional[bool] = Field(default=None, description="""buofl § 1 første ledd bokstav b""", json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta']} })
    omfang: Omfang = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta']} })
    omfang_begrunnelse: Optional[str] = Field(default=None, description="""Kort begrunnelse når omfang er utenfor eller uavklart. Mangler den, bruker review/ en fast tekst.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta']} })
    sitater: Optional[list[Feltsitat]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta', 'Eskalering', 'Funn']} })

    @field_validator('kontrakt_id')
    def pattern_kontrakt_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid kontrakt_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid kontrakt_id format: {v}"
            raise ValueError(err_msg)
        return v


class Verifisering(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    ordrett: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Verifisering']} })
    stotter: Beslutning = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Verifisering']} })
    status: Verifiseringsstatus = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Verifisering', 'Funn', 'Kjoring', 'Funnvurdering']} })


class Sitat(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    ledd_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Sitat', 'VerifiserPastand']} })
    tekst: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })
    verifisering: Optional[Verifisering] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Sitat']} })

    @field_validator('ledd_id')
    def pattern_ledd_id(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledd_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledd_id format: {v}"
            raise ValueError(err_msg)
        return v


class Pastand(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    tekst: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })
    sitat: Sitat = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Pastand', 'VerifiserPastand']} })


class FunnUtkast(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    begrunnelse: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Eskalering', 'Funn']} })
    forslag_tekst: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Funn']} })
    alvorlighet: Alvorlighet = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Funn', 'Playbookregel']} })
    pastander: Optional[list[Pastand]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Verifiseringsforesporsel']} })


class Eskalering(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    vurdering: Vurdering = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Eskalering', 'Funn']} })
    begrunnelse: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Eskalering', 'Funn']} })
    sitater: Optional[list[Sitat]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta', 'Eskalering', 'Funn']} })
    usikker: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Eskalering']} })


class Funn(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    kjoring_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Funn', 'KjoringStartet']} })
    klausul_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Funn']} })
    type: Funntype = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt', 'Beslutning', 'Funn']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Funn', 'Playbookregel']} })
    vurdering: Vurdering = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Eskalering', 'Funn']} })
    alvorlighet: Alvorlighet = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Funn', 'Playbookregel']} })
    begrunnelse: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Eskalering', 'Funn']} })
    forslag_tekst: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Funn']} })
    sitater: Optional[list[Sitat]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta', 'Eskalering', 'Funn']} })
    regelbrudd: Optional[list[Regelbrudd]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Funn']} })
    avgjort_av: AvgjortAv = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Funn']} })
    status: Funnstatus = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Verifisering', 'Funn', 'Kjoring', 'Funnvurdering']} })
    promptversjon: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Funn']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('kjoring_id')
    def pattern_kjoring_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid kjoring_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid kjoring_id format: {v}"
            raise ValueError(err_msg)
        return v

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


class Fremdrift(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    klausuler: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontrakt', 'Fremdrift']} })
    ferdige: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Fremdrift']} })


class Kjoring(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    kontrakt_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kontraktsfakta', 'Kjoring']} })
    status: Kjoringsstatus = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Verifisering', 'Funn', 'Kjoring', 'Funnvurdering']} })
    fremdrift: Fremdrift = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kjoring']} })
    startet: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kjoring']} })
    ferdig: Optional[datetime ] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kjoring']} })
    kostnad_usd: Decimal = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Kjoring']} })
    feil: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Kjoring']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('kontrakt_id')
    def pattern_kontrakt_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid kontrakt_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid kontrakt_id format: {v}"
            raise ValueError(err_msg)
        return v


class Betingelse(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    felt: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Feltsitat', 'Betingelse']} })
    operator: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Betingelse']} })
    verdi: Any = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Betingelse']} })

    @field_validator('operator')
    def pattern_operator(cls, v):
        pattern=re.compile(r"^(<|<=|==|>=|>|!=)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid operator format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid operator format: {v}"
            raise ValueError(err_msg)
        return v


class Playbookregel(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Begrep',
                       'Klausul',
                       'Kontrakt',
                       'Funn',
                       'Kjoring',
                       'Playbookregel']} })
    begrep: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Funn', 'Playbookregel']} })
    beskrivelse: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Playbookregel']} })
    alvorlighet: Alvorlighet = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Funn', 'Playbookregel']} })
    betingelse: Optional[Betingelse] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Playbookregel']} })
    instruksjon: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Playbookregel']} })
    forankret_i: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Playbookregel']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^[RP]-[A-Z]+-\d{2}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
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

    @field_validator('forankret_i')
    def pattern_forankret_i(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid forankret_i format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid forankret_i format: {v}"
            raise ValueError(err_msg)
        return v


class StegMaal(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    steg: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StegMaal']} })
    presisjon: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StegMaal']} })
    dekning: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StegMaal']} })


class EvalRapport(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    kjort: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    kontrakter: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    plantede_feil: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    funnet: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    falske_alarmer: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    feil_henvisninger_per_100: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    eskaleringsandel: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    kostnad_per_kontrakt_usd: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    tid_per_kontrakt_s: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })
    per_steg: Optional[list[StegMaal]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['EvalRapport']} })


class Sokeforesporsel(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    tekst: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })
    lover: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Sokeforesporsel']} })
    k: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Sokeforesporsel']} })

    @field_validator('lover')
    def pattern_lover(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid lover format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid lover format: {v}"
            raise ValueError(err_msg)
        return v


class VerifiserPastand(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    tekst: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Ledd',
                       'Klausul',
                       'Feltsitat',
                       'Sitat',
                       'Pastand',
                       'Sokeforesporsel',
                       'VerifiserPastand']} })
    ledd_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Regelbrudd', 'Sitat', 'VerifiserPastand']} })
    sitat: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Pastand', 'VerifiserPastand']} })

    @field_validator('ledd_id')
    def pattern_ledd_id(cls, v):
        pattern=re.compile(r"^LOV-\d{4}-\d{2}-\d{2}-\d+/§\d+(-\d+)?[a-z]?/\d+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledd_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledd_id format: {v}"
            raise ValueError(err_msg)
        return v


class Verifiseringsforesporsel(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    pastander: list[VerifiserPastand] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FunnUtkast', 'Verifiseringsforesporsel']} })


class Funnvurdering(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    status: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Verifisering', 'Funn', 'Kjoring', 'Funnvurdering']} })
    kommentar: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Funnvurdering']} })

    @field_validator('status')
    def pattern_status(cls, v):
        pattern=re.compile(r"^(godkjent|avvist)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid status format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid status format: {v}"
            raise ValueError(err_msg)
        return v


class KjoringStartet(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://juss-demo.local/kontrakter'})

    kjoring_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Funn', 'KjoringStartet']} })

    @field_validator('kjoring_id')
    def pattern_kjoring_id(cls, v):
        pattern=re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid kjoring_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid kjoring_id format: {v}"
            raise ValueError(err_msg)
        return v


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Ledd.model_rebuild()
Begrep.model_rebuild()
Anker.model_rebuild()
Klausul.model_rebuild()
Kontrakt.model_rebuild()
Kandidat.model_rebuild()
Sannsynlighet.model_rebuild()
Beslutning.model_rebuild()
Regelbrudd.model_rebuild()
Feltsitat.model_rebuild()
Kontraktsfakta.model_rebuild()
Verifisering.model_rebuild()
Sitat.model_rebuild()
Pastand.model_rebuild()
FunnUtkast.model_rebuild()
Eskalering.model_rebuild()
Funn.model_rebuild()
Fremdrift.model_rebuild()
Kjoring.model_rebuild()
Betingelse.model_rebuild()
Playbookregel.model_rebuild()
StegMaal.model_rebuild()
EvalRapport.model_rebuild()
Sokeforesporsel.model_rebuild()
VerifiserPastand.model_rebuild()
Verifiseringsforesporsel.model_rebuild()
Funnvurdering.model_rebuild()
KjoringStartet.model_rebuild()
