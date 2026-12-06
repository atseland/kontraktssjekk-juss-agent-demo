"""Lovdatas åpne data → strukturerte ledd.

Kilde: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2 (NLOD 2.0).
Arkivet hentes én gang og caches i .data/lovdata/ (gitignored).

Markupen (kontrollert mot arkivet 2026-12-06):
  <article class="legalArticle" data-name="§18">            paragraf
    <span class="legalArticleTitle">Dagmulkt</span>         paragraftittel
    <article class="legalP" id="…-paragraf-N-ledd-M">        ledd (buofl, fkjl, avtl)
    <article class="numberedLegalP" id="…-nummer-M">(M) …   nummerert ledd (hvtjl, avhl, finavtl)
      <li data-name="a.">…</li>                              bokstavpunkt, blir med i leddet
      <p class="leddfortsettelse">…</p>                      tekst etter punktlista, blir med
  <article class="changesToParent">Endra med lov …</article> endringsnotat, søsken av leddene
  <section><h2>Kapittel 5 …</h2>                             kapitteloverskrift, utenfor paragrafen
  <sup class="footnotereference">1</sup>                    fotnotemerke i teksten, hoppes over

Leddene leses som DOM, ikke regex, så endringsnotater og kapitteloverskrifter ikke kan lekke inn.
"""
from __future__ import annotations

import re
import tarfile
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
ARKIV_URL = "https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2"
ARKIV_FIL = ROT / ".data" / "lovdata" / "gjeldende-lover.tar.bz2"
AGENT = "Mozilla/5.0 (kontraktssjekk-poc)"


@dataclass(frozen=True)
class LovKilde:
    id: str
    kort: str
    fil: str  # sti i arkivet


# Lovene i omfang. Filnavnet i arkivet er nl-ÅÅÅÅMMDD-NNN.xml.
LOVER: list[LovKilde] = [
    LovKilde("LOV-1997-06-13-43", "buofl", "nl/nl-19970613-043.xml"),
    LovKilde("LOV-1992-07-03-93", "avhl", "nl/nl-19920703-093.xml"),
    LovKilde("LOV-2002-06-21-34", "fkjl", "nl/nl-20020621-034.xml"),
    LovKilde("LOV-1918-05-31-4", "avtl", "nl/nl-19180531-004.xml"),
    LovKilde("LOV-2020-12-18-146", "finavtl", "nl/nl-20201218-146.xml"),
    LovKilde("LOV-1989-06-16-63", "hvtjl", "nl/nl-19890616-063.xml"),
]


@dataclass
class Ledd:
    lov_id: str
    paragraf: str
    ledd_nr: int
    tekst: str
    paragraf_tittel: str = ""


@dataclass
class Lov:
    id: str
    tittel: str
    ledd: list[Ledd] = field(default_factory=list)


def lag_ledd_id(lov_id: str, paragraf: str, ledd: int) -> str:
    """LeddId etter docs/kontrakter.md §1.1: `{LovId}/§{paragraf}/{ledd}`."""
    return f"{lov_id}/§{paragraf}/{ledd}"


def lag_paragraf_id(lov_id: str, paragraf: str) -> str:
    return f"{lov_id}/§{paragraf}"


def lovdata_url(lov_id: str, paragraf: str) -> str:
    """Lenke til paragrafen hos Lovdata, f.eks. https://lovdata.no/lov/1997-06-13-43/§18."""
    return f"https://lovdata.no/lov/{lov_id.removeprefix('LOV-')}/§{paragraf}"


def lov_url(lov_id: str) -> str:
    return f"https://lovdata.no/lov/{lov_id.removeprefix('LOV-')}"


def hent_arkiv(fil: Path = ARKIV_FIL) -> Path:
    """Laster ned arkivet hvis det ikke ligger i cachen."""
    if not fil.exists():
        fil.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(ARKIV_URL, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = r.read()
        tmp = fil.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(fil)
    return fil


def les_fra_arkiv(filer: list[str], arkiv: Path | None = None) -> dict[str, str]:
    """XML for de oppgitte filene i arkivet."""
    with tarfile.open(arkiv or hent_arkiv(), mode="r:bz2") as tar:
        return {f: tar.extractfile(f).read().decode("utf-8") for f in filer}


# --- parser -------------------------------------------------------------------------------

_LEDD_ID = re.compile(r"-paragraf-\d+-(?:ledd|nummer)-(\d+)$")
_NUMMER_FORAN = re.compile(r"^\(\d+\)\s*")


def _klasse(el: ET.Element) -> str:
    return el.get("class", "")


def _tekst(el: ET.Element) -> str:
    """All tekst i elementet. Bokstavpunkter får bokstaven foran («a. …»)."""
    deler: list[str] = []

    def gaa(e: ET.Element):
        if e.tag == "li" and e.get("data-name"):
            deler.append(f" {e.get('data-name')} ")
        if e.text:
            deler.append(e.text)
        for barn in e:
            # Endringsnotat inni et ledd (sjelden) og fotnotehenvisninger («fastset.¹») hoppes over.
            if _klasse(barn) in ("changesToParent", "footnotereference", "footnote", "footnotes"):
                if barn.tail:
                    deler.append(barn.tail)
                continue
            gaa(barn)
            if barn.tail:
                deler.append(barn.tail)

    gaa(el)
    return re.sub(r"\s+", " ", "".join(deler)).strip()


def les_lov(xml: str, lov_id: str) -> Lov:
    """Alle ledd i en lov fra Lovdata-XML."""
    rot = ET.fromstring(xml)
    tittel_el = rot.find("./head/title")
    lov = Lov(id=lov_id, tittel=(tittel_el.text or "").strip() if tittel_el is not None else "")
    for art in rot.iter("article"):
        if _klasse(art) != "legalArticle" or not (art.get("data-name") or "").startswith("§"):
            continue
        paragraf = art.get("data-name")[1:]
        t = art.find(".//span[@class='legalArticleTitle']")
        ptittel = _tekst(t).rstrip(".") if t is not None else ""
        for barn in art:
            if barn.tag != "article" or _klasse(barn) not in ("legalP", "numberedLegalP"):
                continue
            m = _LEDD_ID.search(barn.get("id", ""))
            if not m:
                continue
            tekst = _NUMMER_FORAN.sub("", _tekst(barn))
            if tekst:
                lov.ledd.append(Ledd(lov_id, paragraf, int(m.group(1)), tekst, ptittel))
    return lov


def lovtekst(xml: str, lov_id: str = "") -> str:
    """Én linje per ledd: «§ 18 (2) Dersom ikkje høgare mulkt …», med paragraftittel over."""
    ut, forrige = [], None
    for ledd in les_lov(xml, lov_id).ledd:
        if ledd.paragraf != forrige:
            ut.append(f"\n§ {ledd.paragraf}. {ledd.paragraf_tittel}".rstrip())
            forrige = ledd.paragraf
        ut.append(f"§ {ledd.paragraf} ({ledd.ledd_nr}) {ledd.tekst}")
    return "\n".join(ut).strip() + "\n"


def les_lovene(arkiv: Path | None = None) -> list[tuple[LovKilde, Lov]]:
    xml = les_fra_arkiv([k.fil for k in LOVER], arkiv)
    return [(k, les_lov(xml[k.fil], k.id)) for k in LOVER]
