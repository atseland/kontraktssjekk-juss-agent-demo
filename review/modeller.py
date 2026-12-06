"""Det som går gjennom Temporal: bare ID-er og små sammendrag (docs/kontrakter.md §3).

Store payloads (Kontrakt, kandidater, fakta, utkast) ligger i steg_resultat og leses av aktivitetene.
Rene dataklasser, så de virker i workflow-sandkassen og med standard datakonverter.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GjennomgangInput:
    kjoring_id: str
    fil_ref: str            # sti på disk, f.eks. .data/filer/<kjoring_id>/<filnavn>
    schema_versjon: str


@dataclass
class Steg:
    """Inndata til hver aktivitet.

    tilstand: Kjoring slik workflowen ser den nå (samme form som query `status`). Hver aktivitet
    skriver den til kjoring-tabellen før den gjør jobben sin, så Postgres følger workflowen.
    data: små parametere fra workflowen (vurdering, avgjort_av …).
    """
    kjoring_id: str
    klausul_id: str | None = None
    begrep: str | None = None
    tilstand: dict = field(default_factory=dict)
    data: dict = field(default_factory=dict)
