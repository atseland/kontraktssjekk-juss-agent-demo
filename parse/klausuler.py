"""Deler avsnitt og tabeller inn i klausuler etter punktnumrene (1, 1.1, 4.2.1 …).

Regler (se parse/README.md):
- En klausul starter i en overskrift som begynner med et nummer («7 Forsinkelse»), eller i et
  avsnitt som begynner med et nummer i fet skrift («**7.3 Dagmulkt.** …», «**1.1** …»), eller
  med et punktnummer med flere nivåer i vanlig skrift («9.9 For å sikre …»).
- Nummeret må være større enn forrige punkt og høre til samme eller neste hovedpunkt. Ellers
  er det vanlig tekst (beløp, datoer, «1 400 000 kr»).
- Hver klausul har bare sin egen tekst: overskriften og det som står før første underpunkt.
- Tekst før første punkt blir klausul «0» (Innledning). Vedlegg etter punktene (overskrift
  som starter med «Vedlegg») blir «0.1», «0.2» …, fordi KlausulId bare tillater tall.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from parse.avsnitt import Avsnitt, Blokk, Tabell

_NUMMER = re.compile(r"^(\d+(?:\.\d+)*)\.?(?=\s|$)")
_VEDLEGG = re.compile(r"^vedlegg\b", re.IGNORECASE)


@dataclass
class Utkast:
    nummer: str
    overskrift: str | None
    sti: list[str]
    deler: list[str] = field(default_factory=list)
    fra: int | None = None
    til: int | None = None

    def legg_til(self, tekst: str, indeks: int | None) -> None:
        if tekst:
            self.deler.append(tekst)
        if indeks is not None and indeks >= 0:
            self.fra = indeks if self.fra is None else self.fra
            self.til = indeks

    @property
    def tekst(self) -> str:
        return "\n".join(self.deler)


def _tall(nummer: str) -> tuple[int, ...]:
    return tuple(int(d) for d in nummer.split("."))


def _godtatt(nytt: str, forrige: str | None) -> bool:
    if forrige is None:
        return _tall(nytt)[0] in (0, 1) or len(nytt.split(".")) == 1
    a, b = _tall(nytt), _tall(forrige)
    return a > b and a[0] in (b[0], b[0] + 1)


def _ledende_fet(avsnitt: Avsnitt) -> str:
    """Den fete teksten avsnittet starter med (punktnummer og eventuell tittel)."""
    ut = ""
    for tekst, fet in avsnitt.biter:
        if fet or not tekst.strip() and ut:
            ut += tekst
        elif ut or tekst.strip():
            break
    return ut.strip()


def _fet_etter_nummer(avsnitt: Avsnitt, slutt: int) -> str:
    """Fet tekst som følger rett etter et punktnummer i vanlig skrift («2.1 **Prosjektnavn:** …»)."""
    pos, ut = 0, ""
    for tekst, fet in avsnitt.biter:
        if pos + len(tekst) > slutt or ut:
            hale = tekst[max(0, slutt - pos):]
            if fet:
                ut += hale
            elif hale.strip() or ut:
                break
        pos += len(tekst)
    return ut.strip()


def _start(avsnitt: Avsnitt) -> tuple[str, str | None] | None:
    """(nummer, overskrift) hvis avsnittet starter en klausul."""
    tekst = avsnitt.tekst
    m = _NUMMER.match(tekst)
    if not m:
        return None
    nummer = m.group(1)
    if avsnitt.overskrift_niva is not None:
        tittel = tekst[m.end():].strip()
    else:
        fet = _ledende_fet(avsnitt)
        if _NUMMER.match(fet) and _NUMMER.match(fet).group(1) == nummer:
            tittel = fet[_NUMMER.match(fet).end():].strip()
        elif "." in nummer:  # vanlig skrift: bare punktnumre med flere nivåer («9.9 …»), ikke «2 uker …»
            tittel = _fet_etter_nummer(avsnitt, m.end())
        else:
            return None
    tittel = tittel.rstrip(".:").strip() or None
    return nummer, tittel


def del_i_klausuler(blokker: list[Blokk]) -> list[Utkast]:
    klausuler: list[Utkast] = []
    etiketter: dict[str, str] = {}
    innledning = Utkast(nummer="0", overskrift="Innledning", sti=["0 Innledning"])
    gjeldende: Utkast = innledning
    forrige: str | None = None
    vedlegg = 0
    for blokk in blokker:
        if isinstance(blokk, Tabell):
            gjeldende.legg_til(blokk.tekst, None)
            if gjeldende.fra is None:  # klausul som bare er en tabell: ankre i avsnittet før
                gjeldende.legg_til("", blokk.etter)
            continue
        tekst = blokk.tekst
        if not tekst:
            continue
        start = _start(blokk)
        if start and start[0] != "0" and _godtatt(start[0], forrige):
            nummer, overskrift = start
            etikett = f"{nummer} {overskrift}" if overskrift else nummer
            deler = nummer.split(".")
            forfedre = [etiketter[".".join(deler[:i])] for i in range(1, len(deler)) if ".".join(deler[:i]) in etiketter]
            etiketter[nummer] = etikett
            gjeldende = Utkast(nummer=nummer, overskrift=overskrift, sti=forfedre + [etikett])
            klausuler.append(gjeldende)
            forrige = nummer
        elif blokk.overskrift_niva is not None and forrige is not None and _VEDLEGG.match(tekst):
            vedlegg += 1
            gjeldende = Utkast(nummer=f"0.{vedlegg}", overskrift=tekst, sti=[tekst])
            klausuler.append(gjeldende)
        gjeldende.legg_til(tekst, blokk.indeks)
    if innledning.deler:
        klausuler.insert(0, innledning)
    for k in klausuler:
        if k.fra is None:
            k.fra = k.til = 0
    return klausuler
