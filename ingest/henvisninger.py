"""Henvisninger mellom ledd, funnet med regex i lovteksten (henvisning.kilde = "regex").

Dekker:
  «§ 12», «§§ 10 og 11», «§§ 42 til 44», «§ 4-19»            → paragraf
  «§ 30 tredje ledd», «§ 12 sjette og sjuande ledd»           → ledd
  «første ledd», «andre og tredje ledd» (uten §)              → ledd i samme paragraf
  «avhendingslova § 4-19», «§ 36 i avtaleloven»               → annen lov i omfang
  «jf. § …»                                                   → type "jf", ellers "henvisning"
Henvisninger til lover utenfor omfang, og mål som ikke finnes, telles og hoppes over.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ingest.lovdata import lag_ledd_id, lag_paragraf_id

ORDENSTALL = {
    "første": 1, "fyrste": 1, "andre": 2, "annet": 2, "annen": 2, "tredje": 3, "fjerde": 4,
    "femte": 5, "sjette": 6, "sjuande": 7, "sjuende": 7, "syvende": 7, "åttande": 8, "åttende": 8,
    "niande": 9, "niende": 9, "tiande": 10, "tiende": 10, "ellevte": 11, "tolvte": 12,
}
_ORD = "|".join(sorted(ORDENSTALL, key=len, reverse=True))
_BINDE = r"\s*(?:,|og|eller|til|–|-)\s*"
LEDDFRASE = re.compile(rf"\b((?:{_ORD})(?:{_BINDE}(?:{_ORD}))*)\s+ledd\b", re.IGNORECASE)
_PAR = r"\d+(?:-\d+)?[a-z]?\b"
PARAGRAFER = re.compile(rf"§§?\s*({_PAR}(?:\s*(?:,|og|eller|til|–)\s*{_PAR})*)")

# Navn på lovene i omfang slik de skrives i lovtekst (bokmål og nynorsk), uten bøyning.
LOVNAVN = {
    "bustadoppføringslova": "LOV-1997-06-13-43", "boligoppføringsloven": "LOV-1997-06-13-43",
    "avhendingslova": "LOV-1992-07-03-93", "avhendingsloven": "LOV-1992-07-03-93",
    "forbrukarkjøpslova": "LOV-2002-06-21-34", "forbrukerkjøpsloven": "LOV-2002-06-21-34",
    "avtalelova": "LOV-1918-05-31-4", "avtaleloven": "LOV-1918-05-31-4",
    "finansavtalelova": "LOV-2020-12-18-146", "finansavtaleloven": "LOV-2020-12-18-146",
    "handverkartenestelova": "LOV-1989-06-16-63", "håndverkertjenesteloven": "LOV-1989-06-16-63",
}
_LOVORD_FOR = re.compile(r"(\w+(?:lova|loven|lov|lovens|lovas))\s*$", re.IGNORECASE)
_LOVORD_ETTER = re.compile(r"^\s*(?:[a-zæøå]+\s+ledd\s+)?i\s+(\w+(?:lova|loven))\b"
                           r"|^\s*i\s+(?:lov|forskrift|samme lov|same lov)\b", re.IGNORECASE)
# «lov 13. mai 1988 nr. 27 om kjøp § 74», «lov om burettslag § 2-13»: lov utenfor omfang.
_LOV_OM_FOR = re.compile(r"\blov(?:\s+av)?(?:\s+\d+\.?\s+\w+\s+\d{4}\s+nr\.\s*\d+)?(?:\s+om\s+[\wæøå ]+?)?\s*$", re.IGNORECASE)
# Mellom to §-er i samme oppramsing («markedsføringsloven §§ 32 til 41, § 42 …»).
_OPPRAMSING = re.compile(r"^(?:\s*(?:,|og|eller)\s*|\s*\w+\s+punktum\s*)*$")
_BOKSTAV = re.compile(r"\s*,?\s*bokstav\s+[a-z]\b(?:\s*(?:,|og|eller|til)\s*[a-z]\b)*")


@dataclass(frozen=True)
class Henvisning:
    fra: str
    til: str
    til_type: str  # "ledd" | "paragraf"
    type: str      # "jf" | "henvisning"
    sikkerhet: float
    kilde: str = "regex"


def _ordenstall(frase: str) -> list[int]:
    ord_ = re.findall(_ORD, frase, re.IGNORECASE)
    tall = [ORDENSTALL[o.lower()] for o in ord_]
    if re.search(r"\btil\b|–", frase) and len(tall) == 2:
        return list(range(tall[0], tall[1] + 1))
    return tall


def _paragrafer(liste: str, finnes: set[str]) -> list[str]:
    """«10 og 11» → [10, 11]; «42 til 44» → [42, 43, 44]. «13-16» er et intervall bare når
    loven ikke har en paragraf som heter 13-16 (avtaleloven bruker bindestrek for intervall)."""
    ut: list[str] = []
    bindestrek_er_intervall = not any("-" in p for p in finnes)
    for d in (x.strip() for x in re.split(r"\s*\b(?:,|og|eller)\b\s*|\s*,\s*", liste)):
        if (m := re.fullmatch(r"(\d+)\s*(til|–|-)\s*(\d+)", d)) and (
                m.group(2) != "-" or (bindestrek_er_intervall and d not in finnes)):
            a, b = int(m.group(1)), int(m.group(3))
            ut += [str(n) for n in range(a, b + 1)] if a < b else [m.group(1), m.group(3)]
        elif m := re.fullmatch(r"(\d+)-(\d+)\s*(?:til|–)\s*(\d+)-(\d+)", d):  # «4-1 til 4-3»
            k1, a, k2, b = (int(x) for x in m.groups())
            ut += [f"{k1}-{n}" for n in range(a, b + 1)] if k1 == k2 and a < b else [f"{k1}-{a}", f"{k2}-{b}"]
        elif m := re.fullmatch(rf"({_PAR})\s*(?:til|–)\s*({_PAR})", d):
            ut += [m.group(1), m.group(2)]
        elif d:
            ut.append(d)
    return ut


def finn_henvisninger(lov_id: str, paragraf: str, ledd_nr: int, tekst: str,
                      paragrafer_i: dict[str, set[str]]) -> tuple[list[Henvisning], int]:
    """Henvisningene i ett ledd. `paragrafer_i` er paragrafene som finnes per lov_id.
    Gir (henvisninger, antall hoppet over fordi de gjelder lover utenfor omfang)."""
    fra = lag_ledd_id(lov_id, paragraf, ledd_nr)
    ut: list[Henvisning] = []
    utenfor = 0
    brukt: list[tuple[int, int]] = []
    forrige_slutt, forrige_lov = -1, lov_id
    for m in PARAGRAFER.finditer(tekst):
        foran = tekst[max(0, m.start() - 80):m.start()]
        maal_lov = lov_id
        lf = _LOVORD_FOR.search(foran)
        le = _LOVORD_ETTER.search(tekst[m.end():m.end() + 60])
        if forrige_slutt >= 0 and _OPPRAMSING.match(tekst[forrige_slutt:m.start()]):
            maal_lov = forrige_lov
        elif lf or le:
            navn = ((lf.group(1) if lf else le.group(1)) or "").lower()
            maal_lov = LOVNAVN.get(navn)
        elif _LOV_OM_FOR.search(foran):
            maal_lov = None
        finnes = paragrafer_i.get(maal_lov, set())
        paragrafer = _paragrafer(m.group(1), finnes)
        slutt = m.end()
        # «§ 1 a» er paragraf 1a når den finnes i loven («§ 36 i avtaleloven» er det ikke).
        if (bm := re.match(r"\s([a-z])\b", tekst[slutt:])) and paragrafer[-1] + bm.group(1) in finnes:
            paragrafer[-1] += bm.group(1)
            slutt += bm.end()
        etter = tekst[slutt:]
        lm = LEDDFRASE.match(etter, len(etter) - len(etter.lstrip()))
        if lm:
            slutt += lm.end()
            if bk := _BOKSTAV.match(tekst, slutt):
                slutt = bk.end()
        brukt.append((m.start(), slutt, maal_lov, paragrafer[-1]))
        forrige_slutt, forrige_lov = slutt, maal_lov
        if maal_lov is None:
            utenfor += 1
            continue
        type_ = "jf" if re.search(r"jf\.?\s*$", foran) else "henvisning"
        if lm:
            for n in _ordenstall(lm.group(1)):
                ut.append(Henvisning(fra, lag_ledd_id(maal_lov, paragrafer[-1], n), "ledd", type_,
                                     0.95 if maal_lov == lov_id else 0.85))
            paragrafer = paragrafer[:-1]
        for p in paragrafer:
            ut.append(Henvisning(fra, lag_paragraf_id(maal_lov, p), "paragraf", type_,
                                 0.9 if maal_lov == lov_id else 0.8))
    # «første ledd» uten § foran: et ledd i samme paragraf, eller i paragrafen rett før
    # når det står «§ 4-1 første ledd, jf. tredje og fjerde ledd».
    for lm in LEDDFRASE.finditer(tekst):
        if any(a <= lm.start() < b for a, b, _, _ in brukt):
            continue
        foran = tekst[max(0, lm.start() - 6):lm.start()]
        type_ = "jf" if re.search(r"jf\.?\s*$", foran) else "henvisning"
        maal_lov, maal_par = lov_id, paragraf
        for a, b, blov, bpar in brukt:
            if b <= lm.start() and re.fullmatch(r"[\s,]*jf\.\s*", tekst[b:lm.start()]):
                maal_lov, maal_par = blov, bpar
        if maal_lov is None:
            utenfor += 1
            continue
        for n in _ordenstall(lm.group(1)):
            if (maal_lov, maal_par, n) != (lov_id, paragraf, ledd_nr):
                ut.append(Henvisning(fra, lag_ledd_id(maal_lov, maal_par, n), "ledd", type_, 0.85))
    # Samme henvisning nevnt flere ganger i leddet teller én gang.
    sett, unike = set(), []
    for h in ut:
        if (h.til, h.type) not in sett:
            sett.add((h.til, h.type))
            unike.append(h)
    return unike, utenfor
