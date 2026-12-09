"""Leser .docx og .pdf til en felles liste med avsnitt og tabeller.

Et `Avsnitt` er en tekstblokk med fete/ikke-fete biter, slik at klausuler.py kan se om et
avsnitt starter med et punktnummer i fet skrift. Tabeller kommer som egne blokker med rader.

Ankeret (`indeks`) betyr:
- .docx: indeksen i python-docx `Document.paragraphs` (tabellceller teller ikke med).
- .pdf: løpenummeret til avsnittet i lista som `les_pdf` lager (tabeller teller ikke med).
Se parse/README.md.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

AVKRYSSING = "☒☐☑"


@dataclass
class Avsnitt:
    """Én tekstblokk. `biter` er (tekst, fet) i rekkefølge."""

    indeks: int
    biter: list[tuple[str, bool]] = field(default_factory=list)
    overskrift_niva: int | None = None  # satt for overskrifter (Heading n / stor skrift i PDF)

    @property
    def tekst(self) -> str:
        return "".join(t for t, _ in self.biter).strip()


@dataclass
class Tabell:
    """En tabell. Står etter avsnittet med indeks `etter` (eller -1 helt først)."""

    etter: int
    rader: list[list[str]]

    @property
    def tekst(self) -> str:
        return "\n".join(" | ".join(r) for r in self.rader)


Blokk = Avsnitt | Tabell


def _ren_celle(tekst: str) -> str:
    return re.sub(r"\s+", " ", tekst).strip()


# ---------------------------------------------------------------- docx

def les_docx(fil: bytes) -> list[Blokk]:
    import docx
    from docx.table import Table

    dok = docx.Document(io.BytesIO(fil))
    liste = _Listemerker(dok)
    blokker: list[Blokk] = []
    indeks = -1
    for el in dok.iter_inner_content():
        if isinstance(el, Table):
            blokker.append(Tabell(etter=indeks, rader=_docx_tabell(el)))
            continue
        indeks += 1
        stil = (el.style.name if el.style is not None else "") or ""
        niva = None
        m = re.match(r"(Heading|Overskrift)\s*(\d+)", stil)
        if m:
            niva = int(m.group(2))
        elif stil == "Title":
            niva = 0
        biter = []
        merke = liste.merke(el)
        if merke:
            biter.append((merke + " ", False))
        for run in el.runs:
            if run.text:
                biter.append((run.text, bool(run.bold)))
        blokker.append(Avsnitt(indeks=indeks, biter=biter, overskrift_niva=niva))
    return blokker


def _docx_tabell(tabell) -> list[list[str]]:
    rader = []
    for rad in tabell.rows:
        celler, sett = [], set()
        for celle in rad.cells:
            if id(celle._tc) in sett:  # sammenslåtte celler gjentas av python-docx
                continue
            sett.add(id(celle._tc))
            celler.append(_ren_celle(celle.text))
        rader.append(celler)
    return rader


class _Listemerker:
    """Finner punktmerket til listeavsnitt (☒/☐ fra pandoc-avkrysning, ellers •, 1., a))."""

    def __init__(self, dok):
        self.niva: dict[tuple[str, str], tuple[str, str]] = {}
        self.tellere: dict[tuple[str, str], int] = {}
        try:
            num = dok.part.numbering_part.element
        except (KeyError, NotImplementedError):
            return
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        abstrakt = {}
        for a in num.iter(f"{w}abstractNum"):
            nivaer = {}
            for lvl in a.iter(f"{w}lvl"):
                fmt = lvl.find(f"{w}numFmt")
                txt = lvl.find(f"{w}lvlText")
                nivaer[lvl.get(f"{w}ilvl")] = (
                    fmt.get(f"{w}val") if fmt is not None else "bullet",
                    txt.get(f"{w}val") if txt is not None else "",
                )
            abstrakt[a.get(f"{w}abstractNumId")] = nivaer
        for n in num.iter(f"{w}num"):
            ref = n.find(f"{w}abstractNumId")
            if ref is None:
                continue
            for ilvl, verdi in abstrakt.get(ref.get(f"{w}val"), {}).items():
                self.niva[(n.get(f"{w}numId"), ilvl)] = verdi

    def merke(self, avsnitt) -> str:
        ppr = avsnitt._p.pPr
        if ppr is None or ppr.numPr is None or ppr.numPr.numId is None:
            return ""
        num_id = str(ppr.numPr.numId.val)
        ilvl = str(ppr.numPr.ilvl.val) if ppr.numPr.ilvl is not None else "0"
        fmt, tekst = self.niva.get((num_id, ilvl), ("bullet", ""))
        if fmt == "bullet":
            return tekst if tekst and tekst[0] in AVKRYSSING else "•"
        nokkel = (num_id, ilvl)
        self.tellere[nokkel] = self.tellere.get(nokkel, 0) + 1
        n = self.tellere[nokkel]
        if fmt == "decimal":
            verdi = str(n)
        elif fmt in ("lowerLetter", "upperLetter"):
            verdi = chr(ord("a") + (n - 1) % 26)
            verdi = verdi.upper() if fmt == "upperLetter" else verdi
        else:
            return "•"
        return re.sub(r"%\d", verdi, tekst) if tekst else verdi + "."


# ---------------------------------------------------------------- pdf

@dataclass
class _Tegn:
    t: str
    x0: float
    x1: float
    y: float  # grunnlinje, origo nede til venstre
    storrelse: float
    fet: bool


@dataclass
class _Linje:
    side: int
    y: float
    storrelse: float
    tegn: list[_Tegn]

    def biter(self) -> list[tuple[str, bool]]:
        """Tegnene i x-rekkefølge, med mellomrom der avstanden tilsier det."""
        ut: list[tuple[str, bool]] = []
        forrige = None
        for c in self.tegn:
            tekst = c.t
            if forrige is not None and c.x0 - forrige.x1 > max(1.0, 0.1 * c.storrelse):
                tekst = " " + tekst
            if ut and ut[-1][1] == c.fet:
                ut[-1] = (ut[-1][0] + tekst, c.fet)
            else:
                ut.append((tekst, c.fet))
            forrige = c
        return ut

    @property
    def tekst(self) -> str:
        return "".join(t for t, _ in self.biter())


_PUNKT_START = re.compile(r"^\d+(\.\d+)*\.?\s")
# Punktnummer i vanlig skrift («9.9 …») etter en avsluttet setning, f.eks. over et sideskift
_UNDERPUNKT_START = re.compile(r"^\d+(\.\d+)+\.?\s")
_konverter = None


def _docling():
    """Docling-konverteren, laget første gang den trengs (modellene lastes da)."""
    global _konverter
    if _konverter is None:
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
        from docling.document_converter import DocumentConverter, PdfFormatOption

        valg = PdfPipelineOptions(do_ocr=False)  # tekst-PDF: teksten ligger i fila, OCR trengs ikke
        valg.table_structure_options.mode = TableFormerMode.ACCURATE
        valg.table_structure_options.do_cell_matching = True
        _konverter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=valg)})
    return _konverter


@dataclass
class _PdfTabell:
    """Én tabell (eller den delen av en tabell som står på én side), med rutenettet fra Docling."""

    side: int
    bbox: tuple[float, float, float, float]  # x0, y0, x1, y1, origo nede til venstre
    kolonner: list[float]  # venstre kant per kolonne, stigende
    rad_topper: list[float]  # øvre kant per rad, synkende
    docling_rader: list[list[str]]
    tegn: list[_Tegn] = field(default_factory=list)

    def inneholder(self, x: float, y: float) -> bool:
        x0, y0, x1, y1 = self.bbox
        return x0 - 1 <= x <= x1 + 1 and y0 - 1 <= y <= y1 + 1

    def rader(self) -> list[list[str]]:
        """Celletekst fra tegnenes posisjon i rutenettet.

        Docling sin celletekst flytter iblant en linje i en høy celle til neste rad. Her hører
        en linje til raden med nærmeste øvre kant over seg (cellene er toppjustert), og radens
        øvre kant er den laveste celletoppen i raden.
        """
        if not self.kolonner or not self.rad_topper or not self.tegn:
            return self.docling_rader
        celler: dict[tuple[int, int], list[_Tegn]] = {}
        for c in self.tegn:
            rad = max([i for i, topp in enumerate(self.rad_topper) if topp + 1 >= c.y] or [0])
            midt = (c.x0 + c.x1) / 2
            kol = max([i for i, x in enumerate(self.kolonner) if x - 2 <= midt] or [0])
            celler.setdefault((rad, kol), []).append(c)
        rader = []
        for r in range(len(self.rad_topper)):
            rad = []
            for k in range(len(self.kolonner)):
                linjer = _grupper_linjer(self.side, celler.get((r, k), []))
                tekst = ""
                for linje in linjer:
                    tekst += linje.tekst if not tekst else _skille(tekst, linje.tekst) + linje.tekst
                rad.append(_ren_celle(tekst))
            if any(rad):
                rader.append(rad)
        return rader


def _pdf_tabeller(fil: bytes, filnavn: str) -> list[_PdfTabell]:
    """Tabellene Docling finner, med rutenett i sidekoordinater."""
    from docling.datamodel.base_models import DocumentStream

    dok = _docling().convert(DocumentStream(name=filnavn, stream=io.BytesIO(fil))).document
    ut = []
    for tabell in dok.tables:
        docling_rader = [r for r in (_rad(rad) for rad in tabell.data.grid) if any(r)]
        for prov in tabell.prov:
            hoyde = dok.pages[prov.page_no].size.height
            b = prov.bbox.to_bottom_left_origin(hoyde)
            bbox = (b.l, b.b, b.r, b.t)
            kolonner: dict[int, float] = {}
            topper: dict[int, float] = {}
            for celle in tabell.data.table_cells:
                if celle.bbox is None:
                    continue
                cb = celle.bbox.to_bottom_left_origin(hoyde)
                if not (b.l - 2 <= (cb.l + cb.r) / 2 <= b.r + 2 and b.b - 2 <= (cb.t + cb.b) / 2 <= b.t + 2):
                    continue
                k, r = celle.start_col_offset_idx, celle.start_row_offset_idx
                if celle.col_span == 1:
                    kolonner[k] = min(kolonner.get(k, cb.l), cb.l)
                if celle.row_span == 1 and celle.text.strip():
                    # laveste topp i raden: Docling kan gi en celle en linje fra raden over
                    topper[r] = min(topper.get(r, cb.t), cb.t)
            ut.append(_PdfTabell(
                side=prov.page_no,
                bbox=bbox,
                kolonner=[kolonner[k] for k in sorted(kolonner)],
                rad_topper=[topper[r] for r in sorted(topper)],
                docling_rader=docling_rader,
            ))
            docling_rader = []  # en tabell over flere sider: Docling-radene står på første del
    return ut


def _rad(rad) -> list[str]:
    """Cellene i en rad. Docling gjentar celler som spenner over flere kolonner; ta dem én gang."""
    ut, sett = [], set()
    for c in rad:
        nokkel = (c.start_row_offset_idx, c.start_col_offset_idx)
        if nokkel not in sett:
            sett.add(nokkel)
            ut.append(_ren_celle(c.text))
    return ut


def _pdf_linjer(fil: bytes, tabeller: list[_PdfTabell]) -> list[tuple[int, float, object]]:
    """Linjer og tabeller i leserekkefølge: (side, y, _Linje | rader)."""
    import ctypes

    import pypdfium2 as pdfium
    from pypdfium2 import raw

    pdf = pdfium.PdfDocument(fil)
    elementer: list[tuple[int, float, object]] = []
    buf = ctypes.create_string_buffer(256)
    flagg = ctypes.c_int()
    try:
        for sidenr in range(len(pdf)):
            side = pdf[sidenr]
            tp = side.get_textpage()
            sidens_tabeller = [t for t in tabeller if t.side == sidenr + 1]
            tegn: list[_Tegn] = []
            for i in range(tp.count_chars()):
                c = tp.get_text_range(i, 1)
                if not c or c.isspace() or raw.FPDFText_IsGenerated(tp.raw, i) == 1:
                    continue
                x0, _b, x1, _t = tp.get_charbox(i, loose=True)
                ox, oy = ctypes.c_double(), ctypes.c_double()
                raw.FPDFText_GetCharOrigin(tp.raw, i, ctypes.byref(ox), ctypes.byref(oy))
                raw.FPDFText_GetFontInfo(tp.raw, i, buf, 256, ctypes.byref(flagg))
                navn = buf.value.decode("latin-1", "replace").lower()
                fet = "bold" in navn or raw.FPDFText_GetFontWeight(tp.raw, i) >= 600
                t = _Tegn(c, x0, x1, oy.value, raw.FPDFText_GetFontSize(tp.raw, i), fet)
                tabell = next((tb for tb in sidens_tabeller if tb.inneholder((x0 + x1) / 2, oy.value)), None)
                (tabell.tegn if tabell else tegn).append(t)
            for linje in _grupper_linjer(sidenr + 1, tegn):
                elementer.append((sidenr + 1, linje.y, linje))
            for tabell in sidens_tabeller:
                elementer.append((sidenr + 1, tabell.bbox[3], tabell.rader()))
            tp.close()
            side.close()
    finally:
        pdf.close()
    elementer.sort(key=lambda e: (e[0], -e[1]))
    return elementer


def _grupper_linjer(side: int, tegn: list[_Tegn]) -> list[_Linje]:
    linjer: list[_Linje] = []
    for c in sorted(tegn, key=lambda c: -c.y):
        if linjer and abs(linjer[-1].y - c.y) <= 2.0:
            linjer[-1].tegn.append(c)
        else:
            linjer.append(_Linje(side=side, y=c.y, storrelse=0.0, tegn=[c]))
    for linje in linjer:
        linje.tegn.sort(key=lambda c: c.x0)
        storrelser = sorted(c.storrelse for c in linje.tegn)
        linje.storrelse = storrelser[len(storrelser) // 2]
    return linjer


def les_pdf(fil: bytes, filnavn: str) -> list[Blokk]:
    """Tekst fra tegnenes posisjon (pdfium), tabeller fra Docling.

    Docling sin tekst brukes ikke: den slår sammen og deler avsnitt på tvers av punkter, og
    plasserer avkrysningsbokser (☒/☐) feil når de står i en annen font. Tegnene sortert på
    linje og x gir riktig rekkefølge.
    """
    elementer = _pdf_linjer(fil, _pdf_tabeller(fil, filnavn))
    linjer = [e for _, _, e in elementer if isinstance(e, _Linje)]
    if not linjer:
        return []
    storrelser = sorted(round(linje.storrelse) for linje in linjer)
    brodtekst = max(set(storrelser), key=storrelser.count)
    overskrift_storrelser = sorted({round(linje.storrelse) for linje in linjer if round(linje.storrelse) > brodtekst + 1},
                                   reverse=True)

    blokker: list[Blokk] = []
    gjeldende: Avsnitt | None = None
    forrige: _Linje | None = None
    indeks = -1
    for _side, _y, el in elementer:
        if not isinstance(el, _Linje):
            if el:
                blokker.append(Tabell(etter=indeks, rader=el))
            gjeldende, forrige = None, None
            continue
        storrelse = round(el.storrelse)
        niva = overskrift_storrelser.index(storrelse) + 1 if storrelse in overskrift_storrelser else None
        biter = el.biter()
        ny = (
            gjeldende is None
            or niva != gjeldende.overskrift_niva
            or (niva is None and biter and biter[0][1] and _PUNKT_START.match(el.tekst + " "))
            or (niva is None and forrige is not None and _UNDERPUNKT_START.match(el.tekst)
                and forrige.tekst.rstrip().endswith((".", ":")))
            or (forrige is not None and forrige.side == el.side and forrige.y - el.y > 1.45 * el.storrelse)
        )
        if ny:
            indeks += 1
            gjeldende = Avsnitt(indeks=indeks, biter=[], overskrift_niva=niva)
            blokker.append(gjeldende)
        else:
            _skjot(gjeldende, biter)
            forrige = el
            continue
        gjeldende.biter.extend(biter)
        forrige = el
    return blokker


def _skjot(avsnitt: Avsnitt, biter: list[tuple[str, bool]]) -> None:
    """Legg en ny linje til avsnittet (se _skille)."""
    if not biter:
        return
    siste_tekst, siste_fet = avsnitt.biter[-1]
    avsnitt.biter[-1] = (siste_tekst + _skille(siste_tekst, biter[0][0]), siste_fet)
    avsnitt.biter.extend(biter)


_HENGENDE = re.compile(r"^(og|eller|samt|,)(\s|$)")


def _skille(forrige: str, neste: str) -> str:
    """Mellomrom mellom to linjer, men ikke etter bindestrek («TK-2026-» + «017»).

    Unntak: hengende bindestrek («endrings-» + «og tilleggsarbeid») beholder mellomrommet.
    """
    if forrige.endswith("-") and not _HENGENDE.match(neste.lstrip()):
        return ""
    return " "
