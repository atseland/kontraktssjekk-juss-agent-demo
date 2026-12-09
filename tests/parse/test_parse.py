"""parse/: utviklingssettet U1–U6 parset og sammenlignet med .md-versjonen av samme kontrakt.

.md-fila er fasit for hvilke punktnumre som finnes og hva som står i dem. Teksten sammenlignes
etter normalisering (markdown-tegn, tabellstreker og mellomrom fjernes; avkrysning beholdes
som ☒/☐). PDF-tabeller som brytes over sideskift, sammenlignes som ordmengde (KJENTE_AVVIK).
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path

import docx
import pytest

from parse import KONTRAKT_IMPLEMENTASJONER, FalskDocumentParser, KontraktParser
from schema.python.kontrakt import Kontrakt

SETT = Path(__file__).resolve().parents[2] / "samples" / "contracts"
FILER = sorted(p for p in SETT.iterdir() if p.suffix in (".docx", ".pdf"))

# (fil, nummer) → (grunn, sjekk). sjekk er enten "ordmengde" (alle ordene i .md finnes, i
# annen rekkefølge eller med noe ekstra) eller (fra, til): rett .md-teksten før ordrett sammenligning.
KJENTE_AVVIK = {
    ("U5-bygg-etter-tomtekjop", "13.1"): (("tabellrad brutt over sideskift; «revisjon 2» havner i gjentatt "
                                          "tabellhode på neste side"), "ordmengde"),
    ("U5-bygg-etter-tomtekjop", "14.1"): ("signaturtabell: Docling slår sammen navnerad og streker til én rad",
                                          "ordmengde"),
    ("U2-hytte-egen-tomt", "7.1"): ("PDF-en mangler punktumet etter «merverdiavgift» (sjekket visuelt)",
                                    ("merverdiavgift. Fastprisen", "merverdiavgift Fastprisen")),
}

_MD_PUNKT = re.compile(r"^(?:##\s+|\*\*)(\d+(?:\.\d+)*)[.\s*]")


def md_klausuler(md: str) -> dict[str, str]:
    """Punktnummer → tekst fra .md-fila. «0» er teksten før første punkt, «0.n» vedlegg."""
    ut: dict[str, list[str]] = {"0": []}
    gjeldende, vedlegg = "0", 0
    for linje in md.splitlines():
        m = _MD_PUNKT.match(linje)
        if m:
            gjeldende = m.group(1)
            ut[gjeldende] = []
        elif re.match(r"^#+\s+Vedlegg\b", linje):
            vedlegg += 1
            gjeldende = f"0.{vedlegg}"
            ut[gjeldende] = []
        ut[gjeldende].append(linje)
    return {k: "\n".join(v) for k, v in ut.items() if normaliser("\n".join(v))}


def normaliser(tekst: str) -> str:
    linjer = []
    for linje in tekst.splitlines():
        s = linje.strip()
        if re.fullmatch(r"\|?(\s*:?-{3,}:?\s*\|)+\s*:?-*:?\s*\|?", s) or s == "---":
            continue  # tabellskille og vannrett strek
        s = re.sub(r"^#+\s+", "", s)
        s = re.sub(r"^[-*]\s+\[[xX]\]\s*", "☒ ", s)
        s = re.sub(r"^[-*]\s+\[\s\]\s*", "☐ ", s)
        s = re.sub(r"^(?:[-*•]\s+)", "", s)
        s = s.replace("**", "").replace("|", " ").replace("\\", "").replace("`", "")
        linjer.append(s)
    return re.sub(r"\s+", " ", " ".join(linjer)).strip()


@pytest.fixture(scope="module")
def parset() -> dict[str, Kontrakt]:
    parser = KontraktParser()
    return {f.stem: parser.parse(f.read_bytes(), f.name) for f in FILER}


def test_utviklingssettet_finnes():
    assert {f.stem.split("-")[0] for f in FILER} == {"U1", "U2", "U3", "U4", "U5", "U6"}


@pytest.mark.parametrize("fil", FILER, ids=lambda f: f.stem.split("-")[0])
def test_kontraktfelt(fil, parset):
    k = parset[fil.stem]
    assert k.filnavn == fil.name
    assert k.sha256 == hashlib.sha256(fil.read_bytes()).hexdigest()
    assert getattr(k.type, "value", k.type) == "buofl_oppforing"
    assert re.fullmatch(r"[0-7][0-9A-HJKMNP-TV-Z]{25}", k.id)
    for kl in k.klausuler:
        assert kl.id == f"{k.id}/{kl.nummer}"
        assert 0 <= kl.anker.fra_avsnitt <= kl.anker.til_avsnitt
    numre = [kl.nummer for kl in k.klausuler]
    assert len(numre) == len(set(numre)), "et punktnummer er brukt to ganger"


@pytest.mark.parametrize("fil", FILER, ids=lambda f: f.stem.split("-")[0])
def test_samme_punkter_som_md(fil, parset):
    md = md_klausuler(fil.with_suffix(".md").read_text(encoding="utf-8"))
    numre = [kl.nummer for kl in parset[fil.stem].klausuler]
    assert numre == list(md), f"mangler {set(md) - set(numre)}, ekstra {set(numre) - set(md)}"


@pytest.mark.parametrize("fil", FILER, ids=lambda f: f.stem.split("-")[0])
def test_teksten_stemmer_med_md(fil, parset):
    md = md_klausuler(fil.with_suffix(".md").read_text(encoding="utf-8"))
    feil = []
    for kl in parset[fil.stem].klausuler:
        venter, fikk = normaliser(md.get(kl.nummer, "")), normaliser(kl.tekst)
        _, sjekk = KJENTE_AVVIK.get((fil.stem, kl.nummer), (None, None))
        if sjekk == "ordmengde":
            if Counter(venter.split()) - Counter(fikk.split()):
                feil.append(f"{kl.nummer} (ordmengde)\n  md:   {venter}\n  fikk: {fikk}")
            continue
        if sjekk:
            venter = venter.replace(*sjekk)
        if venter != fikk:
            feil.append(f"{kl.nummer}\n  md:   {venter}\n  fikk: {fikk}")
    assert not feil, "\n".join(feil)


@pytest.mark.parametrize("fil", [f for f in FILER if f.suffix == ".docx"], ids=lambda f: f.stem.split("-")[0])
def test_docx_anker_peker_paa_avsnittet(fil, parset):
    avsnitt = docx.Document(str(fil)).paragraphs
    for kl in parset[fil.stem].klausuler:
        forste = avsnitt[kl.anker.fra_avsnitt].text.strip()
        if kl.nummer.startswith("0"):
            assert forste and forste in kl.tekst
        else:
            assert forste.startswith(kl.nummer), f"{kl.nummer}: avsnitt {kl.anker.fra_avsnitt} er {forste[:40]!r}"
        assert avsnitt[kl.anker.til_avsnitt].text.strip() in kl.tekst


def test_overskrift_og_sti(parset):
    u4 = {kl.nummer: kl for kl in parset["U4-mindre-arbeid-under-2G"].klausuler}
    assert u4["7.3"].overskrift == "Dagmulkt"
    assert u4["4.2.1"].sti == ["4 Byggeplass og forbrukernes medvirkning", "4.2 Materialer fra forbrukerne",
                               "4.2.1 Levering"]
    assert u4["5"].overskrift == "Fastpris, betaling og endringer"
    u1 = {kl.nummer: kl for kl in parset["U1-ferdighus-egen-tomt"].klausuler}
    assert u1["7.1.2"].overskrift is None
    assert u1["7.1.2"].sti == ["7 Garantier og forsikring", "7.1.2"]  # 7.1 finnes ikke
    assert u1["0.1"].overskrift == "Vedlegg A – Leveransebeskrivelse"
    u2 = {kl.nummer: kl for kl in parset["U2-hytte-egen-tomt"].klausuler}
    assert u2["8.2"].overskrift == "Dagmulkt"
    assert "Milepæl | Prosent | Beløp" in u2["7.3"].tekst
    assert "når fundamentet er støpt. | 15 % | 352 500 kr" in u2["7.3"].tekst


def test_avkrysning_i_pdf_staar_ved_riktig_valg(parset):
    u5 = {kl.nummer: kl for kl in parset["U5-bygg-etter-tomtekjop"].klausuler}
    assert "☒ Avtalen inngås uten forbehold. ☐ Gjennomføring er betinget av finansiering." in u5["4.1"].tekst


def test_ukjent_filtype_avvises():
    with pytest.raises(ValueError):
        KontraktParser().parse(b"hei", "kontrakt.txt")


def test_falsk_parser():
    tekst = "# Kontrakt\nInnledende tekst\n1 Parter\n1.1 Partene er enige.\n1.2 Beløpet er 1 400 000 kr.\n"
    k = FalskDocumentParser().parse(tekst.encode(), "x.txt")
    assert [kl.nummer for kl in k.klausuler] == ["0", "1", "1.1", "1.2"]
    assert k.klausuler[2].anker.fra_avsnitt == 3
    assert KONTRAKT_IMPLEMENTASJONER["DocumentParser"][1] is FalskDocumentParser


def test_linjeskift_etter_bindestrek():
    from parse.avsnitt import _skille

    assert "TK-2026-" + _skille("TK-2026-", "017") + "017" == "TK-2026-017"
    assert "endrings-" + _skille("endrings-", "og tillegg") + "og tillegg" == "endrings- og tillegg"
    assert _skille("klage-", "eller mekling") == " "
    assert _skille("ord", "neste") == " "


def test_fasitens_utdrag_staar_i_riktig_klausul(parset):
    """Hver post i samples/contracts/fasit.yaml: klausulen finnes, og utdraget står ordrett i den."""
    import yaml

    feil = []
    for post in yaml.safe_load((SETT / "fasit.yaml").read_text(encoding="utf-8")):
        if not post.get("klausul"):
            continue
        k = {kl.nummer: kl for kl in parset[Path(post["kontrakt"]).stem].klausuler}
        kl = k.get(str(post["klausul"]))
        if kl is None:
            feil.append(f"{post['kontrakt']} {post['klausul']}: klausulen finnes ikke")
        elif post.get("utdrag") and normaliser(post["utdrag"]) not in normaliser(kl.tekst):
            feil.append(f"{post['kontrakt']} {post['klausul']}: utdraget står ikke i klausulen: {post['utdrag']!r}")
    assert not feil, "\n".join(feil)


def test_punktnummer_i_vanlig_skrift():
    """«9.9 tekst» uten fet skrift starter en klausul; et enkelt tall («2 uker …») gjør det ikke."""
    from parse.avsnitt import Avsnitt
    from parse.klausuler import del_i_klausuler

    blokker = [
        Avsnitt(indeks=0, biter=[("2 Eiendom", False)], overskrift_niva=2),
        Avsnitt(indeks=1, biter=[("2.1 ", False), ("Prosjektnavn:", True), (" Smaragd.", False)]),
        Avsnitt(indeks=2, biter=[("2 uker etter signering betales første rate.", False)]),
        Avsnitt(indeks=3, biter=[("2.2 Leveransen omfatter alt arbeid.", False)]),
        Avsnitt(indeks=4, biter=[("1.5 millioner er ikke et punkt bakover.", False)]),
    ]
    klausuler = del_i_klausuler(blokker)
    assert [(k.nummer, k.overskrift) for k in klausuler] == [("2", "Eiendom"), ("2.1", "Prosjektnavn"), ("2.2", None)]
    assert "2 uker" in klausuler[1].tekst and "1.5 millioner" in klausuler[2].tekst


def test_pdf_deler_avsnitt_ved_punktnummer_etter_setning():
    from parse.avsnitt import _UNDERPUNKT_START

    assert _UNDERPUNKT_START.match("6.2 Alle endringer skal avtales skriftlig.")
    assert not _UNDERPUNKT_START.match("2 uker etter signering")
