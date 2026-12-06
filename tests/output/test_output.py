"""output/: kommentarene finnes, har innholdet de skal, og henger på riktig avsnitt.

Rundtur mot ekte filer: parse/ leser U1 (.docx) og U2 (.pdf), output/ skriver kommentarer,
og resultatet åpnes igjen med python-docx.
"""
from __future__ import annotations

import io
from pathlib import Path

import docx
import pytest
from docx.oxml.ns import qn
from ulid import ULID

from output import KONTRAKT_IMPLEMENTASJONER, FalskOutputWriter, KommentarSkriver
from output.skriver import lovdata_lenke
from parse import KontraktParser
from schema.python.kontrakt import Beslutning, Funn, Kontrakt, Sitat, Verifisering

SETT = Path(__file__).resolve().parents[2] / "samples" / "contracts"
LEDD = "LOV-1997-06-13-43/§18/2"


def _verifisering(status: str) -> Verifisering:
    stotter = Beslutning(type="STOTTER_PASTAND", valgt=status == "verifisert", konfidens=0.9,
                         utfall="godta", terskel=0.8, modell="test")
    return Verifisering(ordrett=True, stotter=stotter, status=status)


def _funn(klausul_id: str | None, begrep: str = "kj:Dagmulkt", sitater: list[Sitat] | None = None,
          status: str = "verifisert") -> Funn:
    return Funn(
        id=str(ULID()), kjoring_id=str(ULID()), klausul_id=klausul_id,
        type="mangel" if klausul_id is None else "strid", begrep=begrep,
        vurdering="STRIDER_MOT_LOV", alvorlighet="hoy",
        begrunnelse=f"Begrunnelse for {klausul_id or begrep}.",
        forslag_tekst="Ny tekst som følger loven.",
        sitater=sitater if sitater is not None else [
            Sitat(ledd_id=LEDD, tekst="Dagmulkta skal vere 1 promille", verifisering=_verifisering("verifisert"))],
        avgjort_av="regel", status=status,
    )


def _ankre(dok) -> dict[int, int]:
    """kommentar-id → indeks i dok.paragraphs der kommentaren starter."""
    ut = {}
    for i, p in enumerate(dok.paragraphs):
        for el in p._p.iter(qn("w:commentRangeStart")):
            ut[int(el.get(qn("w:id")))] = i
    return ut


@pytest.fixture(scope="module")
def u1() -> tuple[Kontrakt, bytes]:
    fil = SETT / "U1-ferdighus-egen-tomt.docx"
    return KontraktParser().parse(fil.read_bytes(), fil.name), fil.read_bytes()


def test_kommentarene_henger_paa_klausulens_avsnitt(u1):
    kontrakt, kilde = u1
    k = {kl.nummer: kl for kl in kontrakt.klausuler}
    valgt = ["1", "6.4.2", "7.1.2", "10.3", "15.2", "0.1"]
    funn = [_funn(k[n].id) for n in valgt]
    funn.append(_funn(k["11.1.2"].id, sitater=[
        Sitat(ledd_id="LOV-1997-06-13-43/§15/1", tekst="uverifisert sitat"),  # ingen kontroll
        Sitat(ledd_id=LEDD, tekst="feil sitat", verifisering=_verifisering("uverifisert")),
    ], status="uverifisert"))
    dok = docx.Document(io.BytesIO(KommentarSkriver().skriv(kontrakt, kilde, funn)))

    kommentarer = {c.comment_id: c for c in dok.comments}
    assert len(kommentarer) == len(funn)
    ankre = _ankre(dok)
    original = docx.Document(io.BytesIO(kilde)).paragraphs
    for f in funn:
        kl = next(kl for kl in kontrakt.klausuler if kl.id == f.klausul_id)
        cid = next(cid for cid, c in kommentarer.items() if f.begrunnelse in c.text)
        avsnitt = dok.paragraphs[ankre[cid]]
        assert ankre[cid] == kl.anker.fra_avsnitt, "ingen avsnitt skal være satt inn når alle funn har klausul"
        assert avsnitt.text == original[kl.anker.fra_avsnitt].text
        if not kl.nummer.startswith("0"):
            assert avsnitt.text.startswith(kl.nummer)


def test_kommentarteksten(u1):
    kontrakt, kilde = u1
    kl = next(kl for kl in kontrakt.klausuler if kl.nummer == "10.3")
    f = _funn(kl.id, sitater=[
        Sitat(ledd_id=LEDD, tekst="verifisert sitat", verifisering=_verifisering("verifisert")),
        Sitat(ledd_id="LOV-1997-06-13-43/§15/1", tekst="sitat uten kontroll"),
    ], status="uverifisert")
    dok = docx.Document(io.BytesIO(KommentarSkriver().skriv(kontrakt, kilde, [f])))
    (kommentar,) = list(dok.comments)
    tekst = kommentar.text
    assert kommentar.author == "Kontraktssjekk"
    for del_ in ("Strider mot ufravikelig lov", "Høy", "Begrunnelse for", "Forslag til ny tekst: Ny tekst",
                 f"{LEDD} [verifisert] https://lovdata.no/lov/1997-06-13-43/§18", "«verifisert sitat»",
                 "LOV-1997-06-13-43/§15/1 [UVERIFISERT", "OBS: Funnet har minst ett sitat som ikke er verifisert"):
        assert del_ in tekst, del_


def test_funn_uten_klausul_samles_overst(u1):
    kontrakt, kilde = u1
    kl = next(kl for kl in kontrakt.klausuler if kl.nummer == "7.3")
    funn = [_funn(None, begrep="kj:Garanti"), _funn(None, begrep="kj:Forsikring"), _funn(kl.id),
            _funn(f"{kontrakt.id}/99")]
    dok = docx.Document(io.BytesIO(KommentarSkriver().skriv(kontrakt, kilde, funn)))
    assert dok.paragraphs[0].text.startswith("Kontraktssjekk: funn som ikke gjelder")
    ankre = _ankre(dok)
    assert len(ankre) == 4
    topp = sorted(i for i in ankre.values() if i < 5)
    assert topp == [1, 2, 3]
    assert dok.paragraphs[1].text.startswith("Mangler i kontrakten: kj:Garanti")
    assert "ikke funnet" in dok.paragraphs[3].text
    # klausulen er flyttet like mange avsnitt ned som det ble satt inn øverst (overskrift + 3 + tom linje)
    (klausul_anker,) = [i for i in ankre.values() if i >= 5]
    assert klausul_anker == kl.anker.fra_avsnitt + 5
    assert dok.paragraphs[klausul_anker].text.startswith("7.3")


def test_pdf_gir_ny_docx_med_klausulene():
    fil = SETT / "U2-hytte-egen-tomt.pdf"
    kontrakt = KontraktParser().parse(fil.read_bytes(), fil.name)
    k = {kl.nummer: kl for kl in kontrakt.klausuler}
    funn = [_funn(k["8.2"].id), _funn(k["7.3"].id), _funn(None, begrep="kj:Garanti")]
    dok = docx.Document(io.BytesIO(KommentarSkriver().skriv(kontrakt, fil.read_bytes(), funn)))
    ankre = _ankre(dok)
    kommentarer = {c.comment_id: c.text for c in dok.comments}
    assert len(ankre) == 3
    starter = {dok.paragraphs[i].text.split(" ")[0] for cid, i in ankre.items()}
    assert {"8.2", "7.3"} <= starter
    assert any("Milepæl | Prosent | Beløp" in p.text for p in dok.paragraphs)
    assert all(k in kommentarer for k in ankre)


def test_lovdata_lenke():
    assert lovdata_lenke("LOV-1997-06-13-43/§18/2") == "https://lovdata.no/lov/1997-06-13-43/§18"
    assert lovdata_lenke("LOV-1999-03-26-17/§3-1/2") == "https://lovdata.no/lov/1999-03-26-17/§3-1"
    assert lovdata_lenke("noe annet") is None


def test_falsk_skriver(u1):
    kontrakt, kilde = u1
    ut = FalskOutputWriter().skriv(kontrakt, kilde, [_funn(None)])
    assert "Begrunnelse for kj:Dagmulkt." in "\n".join(p.text for p in docx.Document(io.BytesIO(ut)).paragraphs)
    assert KONTRAKT_IMPLEMENTASJONER["OutputWriter"][1] is FalskOutputWriter
