"""Felles logikk for låsen over porttestene.

Denne fila er selv låst. Den brukes av test_laas.py og av scripts/godkjenn-porter.
Skal virke med systemets python3 (3.9) uten avhengigheter.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Dict, List, Optional

ROT = Path(__file__).resolve().parents[2]
LAAS = ROT / "tests" / "porter" / "LAAS"
REFERANSE = Path(
    os.environ.get(
        "PORTER_REFERANSE",
        str(Path.home() / ".config" / "juss-demo" / "porter-laas.sha256"),
    )
)
# Kopi av sist godkjente innhold, ved siden av referansen. Skrives av scripts/godkjenn-porter.
GODKJENT = REFERANSE.parent / "godkjent"

# Alt under disse katalogene er låst (unntatt LAAS selv, som er hashet i REFERANSE).
LAASTE_KATALOGER = ["tests/porter", ".githooks", "contracts"]
# Enkeltfiler utenfor katalogene som også er låst.
LAASTE_FILER = [
    "docs/moduler.yaml",
    "scripts/godkjenn-porter",
    ".claude/settings.json",
    ".claude/settings.laas.json",
]
IGNORER = {"__pycache__", ".DS_Store", ".pytest_cache"}

ESKALERING = (
    "PORTENDRING KREVER GODKJENNING FRA EIEREN.\n"
    "Ikke endre porttestene eller låsen. Feiler en port, rett implementasjonen.\n"
    "Er en kontraktsendring nødvendig: legg forslaget i tests/porter-forslag/<sti i repoet>\n"
    "og en begrunnelse i docs/kontraktsendringer/NNN-tittel.md, og be eieren kjøre\n"
    "`scripts/godkjenn-porter`."
)


def laaste_stier() -> List[str]:
    stier = set(LAASTE_FILER)
    for katalog in LAASTE_KATALOGER:
        d = ROT / katalog
        if not d.is_dir():
            continue
        for p in d.rglob("*"):
            rel = p.relative_to(ROT)
            if p.is_file() and not (set(rel.parts) & IGNORER) and p != LAAS:
                stier.add(rel.as_posix())
    return sorted(stier)


def sha256(sti: Path) -> str:
    h = hashlib.sha256()
    with open(sti, "rb") as f:
        for blokk in iter(lambda: f.read(65536), b""):
            h.update(blokk)
    return h.hexdigest()


def beregn() -> Dict[str, str]:
    # Filer som ikke finnes, er ikke med. Er de i LAAS, viser avvik() dem som "fjernet".
    return {s: sha256(ROT / s) for s in laaste_stier() if (ROT / s).is_file()}


def les_laas() -> Dict[str, str]:
    if not LAAS.is_file():
        return {}
    resultat = {}
    for linje in LAAS.read_text(encoding="utf-8").splitlines():
        if not linje.strip() or linje.startswith("#"):
            continue
        hash_, sti = linje.split(None, 1)
        resultat[sti.strip()] = hash_
    return resultat


def skriv_laas(hashes: Dict[str, str], godkjent_av: str, tidspunkt: str) -> None:
    linjer = [
        "# Låste porttester. Endres bare med `scripts/godkjenn-porter` (eieren).",
        f"# godkjent: {tidspunkt}  av: {godkjent_av}",
    ]
    linjer += [f"{h}  {s}" for s, h in sorted(hashes.items())]
    LAAS.write_text("\n".join(linjer) + "\n", encoding="utf-8")


def les_referanse() -> Optional[str]:
    if not REFERANSE.is_file():
        return None
    return REFERANSE.read_text(encoding="utf-8").strip() or None


def avvik() -> Dict[str, List[str]]:
    naa, laast = beregn(), les_laas()
    return {
        "endret": sorted(s for s in naa if s in laast and naa[s] != laast[s]),
        "ny": sorted(s for s in naa if s not in laast),
        "fjernet": sorted(s for s in laast if s not in naa),
    }
