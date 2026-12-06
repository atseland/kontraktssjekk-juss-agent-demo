"""OutputWriter: kontrakten som .docx med Word-kommentarer for hvert funn.

- .docx-kilde: kommentarene legges i kildefila, forankret i avsnittene `Klausul.anker` peker
  på (indekser i python-docx `Document.paragraphs`, slik parse/ lager dem).
- PDF-kilde (gjenkjent på `%PDF` i starten): en ny .docx bygges av klausulene, og
  kommentarene forankres i den. Formatet til PDF-en kan ikke gjenskapes.
- Funn uten klausul (mangler) og funn med ukjent klausul samles i et avsnitt øverst, med én
  kommentar per funn.
"""
from __future__ import annotations

import io
import re

import docx
from docx.text.paragraph import Paragraph

from schema.python.kontrakt import Funn, Kontrakt, Sitat

FORFATTER = "Kontraktssjekk"
INITIALER = "KS"

_VURDERING = {
    "SAMSVAR": "Samsvar",
    "STRIDER_MOT_LOV": "Strider mot ufravikelig lov",
    "AVVIK_PLAYBOOK": "Avvik fra byråets playbook",
    "KAN_IKKE_AVGJORES": "Kan ikke avgjøres",
}
_ALVORLIGHET = {"hoy": "Høy", "middels": "Middels", "lav": "Lav"}
_LEDD = re.compile(r"^LOV-(\d{4}-\d{2}-\d{2}-\d+)/§([^/]+)/(\d+)$")


def _verdi(v) -> str:
    return str(getattr(v, "value", v))


def lovdata_lenke(ledd_id: str) -> str | None:
    """Lenke til paragrafen på Lovdata. Leddet har ikke eget anker der, så lenken går til §."""
    m = _LEDD.match(ledd_id)
    return f"https://lovdata.no/lov/{m.group(1)}/§{m.group(2)}" if m else None


def sitatstatus(sitat: Sitat) -> str:
    """'verifisert' bare når kildekontrollen har sagt det. Mangler kontroll: uverifisert."""
    v = sitat.verifisering
    return _verdi(v.status) if v is not None else "uverifisert"


def kommentarlinjer(funn: Funn) -> list[str]:
    """Teksten i kommentaren, én linje per avsnitt."""
    vurdering = _verdi(funn.vurdering)
    linjer = [
        (f"{_VURDERING.get(vurdering, vurdering)} · alvorlighet: {_ALVORLIGHET.get(_verdi(funn.alvorlighet), _verdi(funn.alvorlighet))}"
        f" · {funn.begrep}"),
    ]
    if _verdi(funn.status) == "uverifisert":
        linjer.append("OBS: Funnet har minst ett sitat som ikke er verifisert. Kontroller kilden selv.")
    linjer.append(f"Begrunnelse: {funn.begrunnelse}")
    if funn.forslag_tekst:
        linjer.append(f"Forslag til ny tekst: {funn.forslag_tekst}")
    sitater = funn.sitater or []
    if sitater:
        linjer.append("Lovsitater:")
    for s in sitater:
        status = sitatstatus(s)
        merke = "verifisert" if status == "verifisert" else "UVERIFISERT – ikke bekreftet mot lovteksten"
        lenke = lovdata_lenke(s.ledd_id)
        linjer.append(f"• {s.ledd_id} [{merke}]" + (f" {lenke}" if lenke else ""))
        linjer.append(f"  «{s.tekst}»")
    return linjer


def _legg_til_kommentar(dok, forste: Paragraph, siste: Paragraph, funn: Funn) -> None:
    for p in (forste, siste):
        if not p.runs:
            p.add_run("")
    linjer = kommentarlinjer(funn)
    kommentar = dok.add_comment([forste.runs[0], siste.runs[-1]], text=linjer[0], author=FORFATTER,
                                initials=INITIALER)
    for linje in linjer[1:]:
        kommentar.add_paragraph(linje)


def _bygg_fra_klausuler(kontrakt: Kontrakt):
    """Ny .docx med klausulene (for PDF-kilder). Gir dokumentet og avsnittene per klausul."""
    dok = docx.Document()
    dok.add_heading(f"Kontraktssjekk: {kontrakt.filnavn}", level=1)
    dok.add_paragraph(
        "Kildefila er en PDF. Dette dokumentet er bygd av klausulene parseren fant, "
        "med kommentarene forankret i dem. Formatering og sideoppsett fra PDF-en er ikke med."
    )
    avsnitt: dict[str, tuple[Paragraph, Paragraph]] = {}
    for kl in kontrakt.klausuler or []:
        linjer = [linje for linje in kl.tekst.splitlines() if linje.strip()] or [kl.nummer]
        hovedpunkt = "." not in kl.nummer and kl.nummer != "0"
        forste = dok.add_heading(linjer[0], level=2) if hovedpunkt else dok.add_paragraph(linjer[0])
        siste = forste
        for linje in linjer[1:]:
            siste = dok.add_paragraph(linje)
        avsnitt[kl.id] = (forste, siste)
    return dok, avsnitt


def _fra_kildefil(kontrakt: Kontrakt, kildefil: bytes):
    dok = docx.Document(io.BytesIO(kildefil))
    alle = dok.paragraphs  # hentes før noe settes inn, så indeksene stemmer med parse/
    avsnitt: dict[str, tuple[Paragraph, Paragraph]] = {}
    for kl in kontrakt.klausuler or []:
        fra, til = kl.anker.fra_avsnitt, kl.anker.til_avsnitt
        if 0 <= fra <= til < len(alle):
            avsnitt[kl.id] = (alle[fra], alle[til])
    return dok, avsnitt


def _samleavsnitt(dok, funn: list[Funn]) -> None:
    """Avsnitt øverst for funn uten (kjent) klausul, med én kommentar per funn."""
    body = dok.element.body
    forste = next((el for el in body.iterchildren() if el.tag.endswith(("}p", "}tbl"))), None)

    def nytt(tekst: str, fet: bool = False) -> Paragraph:
        p = dok.add_paragraph()
        p.add_run(tekst).bold = fet
        if forste is not None:  # flytt fra slutten til toppen
            forste.addprevious(p._p)
        return p

    nytt("Kontraktssjekk: funn som ikke gjelder én bestemt klausul", fet=True)
    for f in funn:
        hvor = "Mangler i kontrakten" if f.klausul_id is None else f"Gjelder klausul {f.klausul_id} (ikke funnet)"
        p = nytt(f"{hvor}: {f.begrep} – {_VURDERING.get(_verdi(f.vurdering), _verdi(f.vurdering))}")
        _legg_til_kommentar(dok, p, p, f)
    nytt("")


class KommentarSkriver:
    """Den ekte OutputWriter-en."""

    def skriv(self, kontrakt: Kontrakt, kildefil: bytes, funn: list[Funn]) -> bytes:
        if kildefil.startswith(b"%PDF"):
            dok, avsnitt = _bygg_fra_klausuler(kontrakt)
        else:
            dok, avsnitt = _fra_kildefil(kontrakt, kildefil)
        uten_klausul = []
        for f in funn:
            if f.klausul_id is not None and f.klausul_id in avsnitt:
                _legg_til_kommentar(dok, *avsnitt[f.klausul_id], f)
            else:
                uten_klausul.append(f)
        if uten_klausul:
            _samleavsnitt(dok, uten_klausul)
        ut = io.BytesIO()
        dok.save(ut)
        return ut.getvalue()


class FalskOutputWriter:
    """Testfake: en enkel .docx med ett avsnitt per funn, uten kildefil og uten kommentarer."""

    def skriv(self, kontrakt: Kontrakt, kildefil: bytes, funn: list[Funn]) -> bytes:
        dok = docx.Document()
        dok.add_paragraph(f"Funn for {kontrakt.filnavn}")
        for f in funn:
            dok.add_paragraph(f"{f.klausul_id or 'mangel'}: {f.begrunnelse}")
        ut = io.BytesIO()
        dok.save(ut)
        return ut.getvalue()
