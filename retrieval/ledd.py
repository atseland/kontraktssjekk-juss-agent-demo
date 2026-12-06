"""Ledd fra Postgres (fasiten): tabellen `ledd`, `lov` for kortnavnet og `begrep_ledd` for begrepene.

`hent_ledd(ledd_id)` er oppslaget verify/ trenger (verify.lag_verifier(beslutning, ledd)).
`hent_ledd_mange(ider)` er samme oppslag for mange ID-er i ett kall; retrieveren bruker det til
ledd som bare kom fra grafen.
"""
from __future__ import annotations

from config import innstillinger
from schema.python.kontrakt import Ledd

_SQL = """
SELECT l.id, l.lov_id, lov.kort, l.paragraf, l.ledd_nr, l.tekst, l.url,
       coalesce(array_agg(DISTINCT bl.begrep_id) FILTER (WHERE bl.begrep_id IS NOT NULL), '{}')
FROM ledd l
JOIN lov ON lov.id = l.lov_id
LEFT JOIN begrep_ledd bl ON bl.ledd_id = l.id
WHERE l.id = ANY(%s)
GROUP BY l.id, lov.kort
"""


def _pg_url() -> str:
    return innstillinger()["tjenester"]["postgres_url"]


def hent_ledd_mange(ider: list[str], *, pg_url: str | None = None) -> dict[str, Ledd]:
    """{ledd_id: Ledd} for ID-ene som finnes. ID-er som ikke finnes, er ikke med."""
    if not ider:
        return {}
    import psycopg

    with psycopg.connect(pg_url or _pg_url()) as con, con.cursor() as cur:
        cur.execute(_SQL, (list(dict.fromkeys(ider)),))
        rader = cur.fetchall()
    return {r[0]: Ledd(id=r[0], lov_id=r[1], lov_kort=r[2], paragraf=r[3], ledd_nr=r[4], tekst=r[5], url=r[6],
                       begreper=sorted(r[7])) for r in rader}


def hent_ledd(ledd_id: str) -> Ledd:
    """Ett ledd fra Postgres. Gir KeyError hvis ID-en ikke finnes."""
    funnet = hent_ledd_mange([ledd_id])
    if ledd_id not in funnet:
        raise KeyError(f"Leddet {ledd_id} finnes ikke i Postgres")
    return funnet[ledd_id]


def ledd_fra_indeks(kilde: dict) -> Ledd:
    """Ledd fra et dokument i OpenSearch-indeksen. Indeksen har ikke lov_id, ledd_nr og url,
    så de avledes av ID-en etter konvensjonene i ingest/README.md:
    ledd_id = {LovId}/§{paragraf}/{ledd}, url = https://lovdata.no/lov/{LovId uten «LOV-»}/§{paragraf}.
    tests/retrieval/test_integrasjon.py sjekker at det stemmer med Postgres for alle ledd."""
    lov_id, rest = kilde["id"].split("/§", 1)
    paragraf, ledd_nr = rest.rsplit("/", 1)
    return Ledd(id=kilde["id"], lov_id=lov_id, lov_kort=kilde["lov_kort"], paragraf=paragraf, ledd_nr=int(ledd_nr),
                tekst=kilde["tekst"], url=f"https://lovdata.no/lov/{lov_id.removeprefix('LOV-')}/§{paragraf}",
                begreper=sorted(kilde.get("begreper") or []))
