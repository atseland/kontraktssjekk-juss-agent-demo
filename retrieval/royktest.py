"""Kvalitetsprøve mot de levende lagrene og Opper: `uv run python -m retrieval.royktest`.

Seks klausuler fra samples/contracts/*.md, hver med begrepet som passer og leddet i buofl som er riktig
(satt fra lovteksten i Postgres). Skriver plassen blant de 30, kildene og tiden, med og uten begrep,
for alle lover og bare buofl. Til slutt: én klausul med tre begreper (hvor mye av mengden søket får)
og én rerank med det lengste leddet i Postgres. Koster ca. $0.03 per kjøring.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from retrieval.ledd import hent_ledd_mange
from retrieval.retriever import lag_ekte_retriever
from schema.python.kontrakt import Anker, Kandidat, Klausul

ROT = Path(__file__).resolve().parent.parent / "samples" / "contracts"
B = "LOV-1997-06-13-43"

SAKER = [
    ("dagmulkt", "U1-ferdighus-egen-tomt.md", "10.3", "kj:Dagmulkt", [f"{B}/§18/2"]),
    ("garanti", "U1-ferdighus-egen-tomt.md", "15.2", "kj:Garanti", [f"{B}/§12/3"]),
    ("forskudd", "U2-hytte-egen-tomt.md", "7.3", "kj:Forskudd", [f"{B}/§47/1"]),
    ("overtakelse", "U1-ferdighus-egen-tomt.md", "11.1.2", "kj:Overtakelse", [f"{B}/§15/2"]),
    ("reklamasjon", "U3-full-ombygging.md", "10.1", "kj:Mangel", [f"{B}/§30/1"]),
    ("avbestilling", "U3-full-ombygging.md", "11.2", "kj:Avbestilling", [f"{B}/§52/2", f"{B}/§52/3"]),
]


def klausul(fil: str, nummer: str) -> Klausul:
    """Punktet `**nummer**` til neste nummererte punkt eller overskrift (tabeller blir med)."""
    tekst = (ROT / fil).read_text(encoding="utf-8")
    m = re.search(rf"^\*\*{re.escape(nummer)}[^*]*\*\*.*?(?=^\*\*\d|^## )", tekst, re.DOTALL | re.MULTILINE)
    if not m:
        raise ValueError(f"Fant ikke punkt {nummer} i {fil}")
    return Klausul(id=f"01JF3K7Q2M8V4X6Z9B1C3D5E7G/{nummer}", nummer=nummer,
                   tekst=re.sub(r"\s+", " ", m.group(0).replace("*", "")).strip(),
                   anker=Anker(fra_avsnitt=1, til_avsnitt=1))


def _kilder(k: Kandidat) -> list[str]:
    return [getattr(x, "value", x) for x in k.kilder]


def main() -> None:
    for lover in (None, [B]):
        r = lag_ekte_retriever(lover=lover)
        print(f"\n=== lover: {lover or 'alle'}")
        for navn, fil, nr, begrep, forventet in SAKER:
            k = klausul(fil, nr)
            for begreper in ([begrep], []):
                t = time.time()
                ut = r.finn_kandidater(k, begreper, 30)
                ids = [c.ledd.id for c in ut]
                plass = [f"§{f.split('§')[1]}: " + (f"#{ids.index(f) + 1} {_kilder(ut[ids.index(f)])}"
                                                   if f in ids else "IKKE MED") for f in forventet]
                print(f"{navn:13} {nr:7} {begreper!s:20} {time.time() - t:4.1f}s  {'; '.join(plass)}")
        print(f"kostnad: {r.kostnad.sum_usd:.6f} USD, {len(r.kostnad.kall)} Opper-kall")

    r = lag_ekte_retriever()
    k = klausul("U1-ferdighus-egen-tomt.md", "11.1.2")
    begreper = ["kj:Mangel", "kj:Erstatning", "kj:Overtakelse"]
    ider = r.graf.ledd_for_begrep(begreper, [])
    ut = r.finn_kandidater(k, begreper, 30)
    bare_sok = sum(1 for c in ut if "begrep" not in _kilder(c))
    print(f"\ntre begreper: {len(ider)} begrepsledd i mengden, {bare_sok} av {len(ut)} ut uten kilde «begrep»; "
          f"§15/2 på plass {[c.ledd.id for c in ut].index(f'{B}/§15/2') + 1 if f'{B}/§15/2' in [c.ledd.id for c in ut] else '-'}")

    import psycopg

    from config import innstillinger
    with psycopg.connect(innstillinger()["tjenester"]["postgres_url"]) as con:
        lengste_id, lengde = con.execute("SELECT id, length(tekst) FROM ledd ORDER BY length(tekst) DESC LIMIT 1").fetchone()
    lengste = hent_ledd_mange([lengste_id])[lengste_id]
    svar = r.rerank.rerank("avbestilling", [Kandidat(ledd=lengste, kilder=["bm25"], score=0.0)], 1)
    print(f"lengste ledd {lengste_id} ({lengde} tegn): rerank ga score {svar[0].score:.4f}")
    print(f"kostnad: {r.kostnad.sum_usd:.6f} USD")


if __name__ == "__main__":
    main()
