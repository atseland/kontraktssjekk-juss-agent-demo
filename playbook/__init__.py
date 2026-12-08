"""Byråets playbook: innlesing og validering av playbook/regler.yaml.

    from playbook import les_playbook
    regler = les_playbook()          # list[Playbookregel], validert

Valideringen stopper innlesingen (PlaybookFeil) når en regel
  - ikke passer Playbookregel i contracts/schema.linkml.yaml (id, alvorlighet, operator …),
  - har et begrep som ikke finnes i ontologien,
  - har en betingelse med et felt som ikke finnes i Fakta-klassen for begrepet,
    eller en verdi som ikke passer feltets type,
  - har både eller ingen av `betingelse` og `instruksjon`,
  - har samme id som en annen regel.

Begreper og felt hentes fra de genererte typene i schema/python, som er generert fra
ontology/kontraktsjuss.linkml.yaml.
"""
from __future__ import annotations

from functools import cache
from pathlib import Path

import yaml
from pydantic import TypeAdapter, ValidationError

from schema.python import fakta as F
from schema.python.kontrakt import Playbookregel

FIL = Path(__file__).resolve().with_name("regler.yaml")

# Reglene i regler.yaml er eksempler laget av en agent, ikke byråets standpunkter (eierens valg B4a,
# 2026-12-08). Så lenge dette er True, får hvert AVVIK_PLAYBOOK-funn en merknad om det.
# Sett False når en jurist har skrevet de ekte reglene.
EKSEMPELREGLER = True
EKSEMPELMERKNAD = "Merk: playbook-regelen er et eksempel laget for demoen, ikke byråets standpunkt."

# Feltene alle Fakta-klasser har. De er ikke noe en regel kan sette krav til.
_FELLES = set(F.Fakta.model_fields)


class PlaybookFeil(ValueError):
    """Playbooken er ugyldig. Oppstarten skal stoppe."""


def faktaklasse(begrep: str) -> type[F.Fakta] | None:
    """Fakta-klassen for et begrep (kj:Dagmulkt → DagmulktFakta), eller None om begrepet ikke har en."""
    klasse = getattr(F, begrep.removeprefix("kj:") + "Fakta", None)
    return klasse if isinstance(klasse, type) and issubclass(klasse, F.Fakta) else None


def kjente_begreper() -> set[str]:
    return {f"kj:{b.value}" for b in F.Begrep}


def regelfelt(begrep: str) -> set[str]:
    """Feltene en betingelse kan bruke for begrepet."""
    klasse = faktaklasse(begrep)
    return set(klasse.model_fields) - _FELLES if klasse else set()


def _passer(klasse: type[F.Fakta], felt: str, verdi) -> bool:
    adapter = TypeAdapter(klasse.model_fields[felt].annotation)
    if verdi is None:
        return False
    try:
        adapter.validate_python(verdi, strict=True)
        return True
    except ValidationError:
        pass
    # Enum-verdier står som tekst i YAML.
    if isinstance(verdi, str):
        try:
            adapter.validate_python(verdi)
            return True
        except ValidationError:
            return False
    # YAML skriver 10 som heltall også når feltet er float.
    if isinstance(verdi, int) and not isinstance(verdi, bool):
        try:
            adapter.validate_python(float(verdi), strict=True)
            return True
        except ValidationError:
            return False
    return False


def valider(rader) -> list[Playbookregel]:
    if not isinstance(rader, list):
        raise PlaybookFeil("Playbooken skal være en liste med regler")
    regler, sett, feil = [], set(), []
    begreper = kjente_begreper()
    for i, rad in enumerate(rader):
        hvor = f"regel {i + 1} ({rad.get('id', '?') if isinstance(rad, dict) else '?'})"
        try:
            r = Playbookregel.model_validate(rad)
        except ValidationError as e:
            feil.append(f"{hvor}: {e}")
            continue
        if not r.id.startswith("P-"):
            feil.append(f"{hvor}: playbookregler har id P-…, ikke {r.id}")
        if r.id in sett:
            feil.append(f"{hvor}: id {r.id} er brukt før")
        sett.add(r.id)
        if r.begrep not in begreper:
            feil.append(f"{hvor}: ukjent begrep {r.begrep}")
        if (r.betingelse is None) == (r.instruksjon is None):
            feil.append(f"{hvor}: skal ha enten betingelse eller instruksjon, ikke begge eller ingen")
        if r.betingelse is not None:
            felt = r.betingelse.felt
            if felt not in regelfelt(r.begrep):
                feil.append(f"{hvor}: ukjent felt {felt!r} for {r.begrep}")
            elif not _passer(faktaklasse(r.begrep), felt, r.betingelse.verdi):
                feil.append(f"{hvor}: verdien {r.betingelse.verdi!r} passer ikke feltet {felt!r}")
        regler.append(r)
    if feil:
        raise PlaybookFeil("Ugyldig playbook:\n" + "\n".join(feil))
    return regler


def les_playbook(sti: Path | str | None = None) -> list[Playbookregel]:
    """Les og valider playbooken. Uten sti leses playbook/regler.yaml (bufret)."""
    if sti is None:
        return list(_standard())
    return valider(yaml.safe_load(Path(sti).read_text(encoding="utf-8")) or [])


@cache
def _standard() -> tuple[Playbookregel, ...]:
    return tuple(valider(yaml.safe_load(FIL.read_text(encoding="utf-8")) or []))
