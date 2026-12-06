"""Kjør ingest: uv run python -m ingest [--steg pg,os,neo] [--tørr]

  pg   skjema og lovdata i Postgres (fasiten)
  os   OpenSearch-indeksen `ledd` med embeddings fra Opper (cache i modell_cache)
  neo  Neo4j-grafen

Uten --steg kjøres alle tre. --tørr parser og teller uten å skrive noe.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter

from config import innstillinger, opper_nokkel
from ingest.last import (
    bygg_datasett,
    embedding_tekst,
    embeddings,
    last_neo4j,
    last_opensearch,
    last_postgres,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m ingest", description=__doc__.splitlines()[0])
    p.add_argument("--steg", default="pg,os,neo", help="kommaseparert: pg, os, neo")
    p.add_argument("--tørr", action="store_true", help="bare parse og tell")
    a = p.parse_args(argv)
    steg = {s.strip() for s in a.steg.split(",") if s.strip()}
    if ukjent := steg - {"pg", "os", "neo"}:
        p.error(f"ukjente steg: {sorted(ukjent)}")

    c = innstillinger()
    t = c["tjenester"]
    d = bygg_datasett()
    per_lov = Counter(x.lov_kort for x in d.ledd)
    par_per_lov = Counter(k for k, _ in {(x.lov_kort, x.paragraf) for x in d.ledd})
    print("Lover (paragrafer / ledd):")
    for lov in d.lover:
        print(f"  {lov['kort']:8} {lov['id']:20} {par_per_lov[lov['kort']]:4} / {per_lov[lov['kort']]:4}")
    print(f"  {'sum':29} {sum(par_per_lov.values()):4} / {len(d.ledd):4}")
    print(f"Henvisninger: {len(d.henvisninger)} (til ledd {sum(h.til_type == 'ledd' for h in d.henvisninger)}, "
          f"til paragraf {sum(h.til_type == 'paragraf' for h in d.henvisninger)}); hoppet over: "
          f"{d.henvisninger_utenfor} til lover utenfor omfang, {d.henvisninger_uten_maal} uten mål")
    print(f"begrep_ledd: {len(d.begrep_ledd)} for {len({b for b, _, _ in d.begrep_ledd})} begreper")
    if a.tørr:
        return 0

    if "pg" in steg:
        print("Postgres:", last_postgres(d, t["postgres_url"]))
    if "os" in steg:
        modell = c["modeller"]["embedding"]
        vektorer, kostnad = embeddings([embedding_tekst(x) for x in d.ledd], base_url=c["opper"]["base_url"],
                                       modell=modell, nokkel=opper_nokkel(), pg_url=t["postgres_url"])
        print(f"Embeddings ({modell}): {len(vektorer)} vektorer, kostnad denne kjøringen ${kostnad:.6f} "
              f"(x-opper-cost; 0 når alt kom fra cachen)")
        print("OpenSearch: dokumenter i indeksen ledd:", last_opensearch(d, vektorer, t["opensearch_url"], modell))
    if "neo" in steg:
        print("Neo4j:", last_neo4j(d, t["neo4j_url"], t["neo4j_bruker"], t["neo4j_passord"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
