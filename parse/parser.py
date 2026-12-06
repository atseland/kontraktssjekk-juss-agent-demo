"""DocumentParser: kontraktfil (.docx/.pdf) → Kontrakt med klausuler."""
from __future__ import annotations

import hashlib
from pathlib import PurePath

from ulid import ULID

from parse.avsnitt import Avsnitt, Blokk, les_docx, les_pdf
from parse.klausuler import del_i_klausuler
from schema.python.kontrakt import Anker, Klausul, Kontrakt, Kontraktstype


def filtype(fil: bytes, filnavn: str) -> str:
    """'docx' eller 'pdf', etter endelsen, ellers etter innholdet."""
    endelse = PurePath(filnavn).suffix.lower()
    if endelse in (".docx", ".pdf"):
        return endelse[1:]
    if fil.startswith(b"%PDF"):
        return "pdf"
    if fil.startswith(b"PK"):
        return "docx"
    raise ValueError(f"Ukjent filtype for {filnavn!r}: bare .docx og .pdf støttes")


def lag_kontrakt(blokker: list[Blokk], fil: bytes, filnavn: str) -> Kontrakt:
    kontrakt_id = str(ULID())
    klausuler = [
        Klausul(
            id=f"{kontrakt_id}/{u.nummer}",
            nummer=u.nummer,
            overskrift=u.overskrift,
            tekst=u.tekst,
            sti=u.sti,
            anker=Anker(fra_avsnitt=u.fra, til_avsnitt=u.til),
        )
        for u in del_i_klausuler(blokker)
    ]
    return Kontrakt(
        id=kontrakt_id,
        filnavn=filnavn,
        sha256=hashlib.sha256(fil).hexdigest(),
        type=Kontraktstype.buofl_oppforing,
        klausuler=klausuler,
    )


class KontraktParser:
    """Den ekte parseren: python-docx for .docx, pdfium og Docling (tabeller) for .pdf."""

    def parse(self, fil: bytes, filnavn: str) -> Kontrakt:
        if filtype(fil, filnavn) == "docx":
            blokker = les_docx(fil)
        else:
            blokker = les_pdf(fil, filnavn)
        return lag_kontrakt(blokker, fil, filnavn)


class FalskDocumentParser:
    """Testfake uten Docling: leser fila som UTF-8-tekst, én linje per avsnitt.

    Punktnummer i starten av en linje regnes som fet (klausulstart), og linjer som starter
    med «# » er overskrifter. Slik kan andre moduler lage kontrakter i tester av ren tekst.
    """

    def parse(self, fil: bytes, filnavn: str) -> Kontrakt:
        blokker: list[Blokk] = []
        for i, linje in enumerate(fil.decode("utf-8").splitlines()):
            if linje.startswith("# "):
                blokker.append(Avsnitt(indeks=i, biter=[(linje[2:], False)], overskrift_niva=1))
                continue
            hode, _, rest = linje.partition(" ")
            if hode.rstrip(".").replace(".", "").isdigit():
                biter = [(hode, True), (" " + rest, False)] if rest else [(hode, True)]
            else:
                biter = [(linje, False)]
            blokker.append(Avsnitt(indeks=i, biter=biter))
        return lag_kontrakt(blokker, fil, filnavn)
