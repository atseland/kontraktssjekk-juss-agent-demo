"""Oppslag av lovledd. Grensesnittet `Leddkilde` brukes av GET /ledd, POST /sok og POST /verifiser.

`PostgresLeddkilde` leser tabellene lov, ledd, begrep_ledd og henvisning direkte (Postgres er
fasit, lagring.yaml). Kan senere byttes mot et oppslag i retrieval/ uten at rutene endres.
"""
from __future__ import annotations

from typing import Protocol

from .db import Database
from .modeller import Henvisning, Ledd, Naboledd

_LEDD_SQL = """
SELECT l.id, l.lov_id, lov.kort AS lov_kort, l.paragraf, l.ledd_nr, l.tekst, l.url, l.paragraf_tittel,
       COALESCE(array_agg(b.begrep_id ORDER BY b.begrep_id) FILTER (WHERE b.begrep_id IS NOT NULL),
                '{}') AS begreper
FROM ledd l
JOIN lov ON lov.id = l.lov_id
LEFT JOIN begrep_ledd b ON b.ledd_id = l.id
WHERE l.id = ANY(%s)
GROUP BY l.id, lov.kort
"""


class Leddkilde(Protocol):
    async def hent(self, ledd_id: str) -> Ledd | None:
        """Leddet med nabo-ledd og henvisninger, eller None."""

    async def hent_mange(self, ledd_ider: list[str]) -> dict[str, Ledd]:
        """Leddene uten nabo-ledd og henvisninger, nøklet på ID. Ukjente ID-er mangler."""


def _ledd(rad: dict) -> Ledd:
    return Ledd(**{k: rad[k] for k in ("id", "lov_id", "lov_kort", "paragraf", "ledd_nr", "tekst", "url",
                                       "paragraf_tittel")},
                begreper=list(rad["begreper"] or []))


class PostgresLeddkilde:
    def __init__(self, db: Database):
        self.db = db

    async def hent_mange(self, ledd_ider: list[str]) -> dict[str, Ledd]:
        if not ledd_ider:
            return {}
        async with self.db.forbindelse() as conn:
            rader = await (await conn.execute(_LEDD_SQL, (list(ledd_ider),))).fetchall()
        return {r["id"]: _ledd(r) for r in rader}

    async def hent(self, ledd_id: str) -> Ledd | None:
        async with self.db.forbindelse() as conn:
            rad = await (await conn.execute(_LEDD_SQL, ([ledd_id],))).fetchone()
            if rad is None:
                return None
            ledd = _ledd(rad)
            naboer = await (await conn.execute(
                "SELECT id, ledd_nr, tekst FROM ledd WHERE lov_id = %s AND paragraf = %s AND id <> %s "
                "ORDER BY ledd_nr", (ledd.lov_id, ledd.paragraf, ledd.id))).fetchall()
            # Henvisninger kan peke på leddet eller på hele paragrafen (til_type = paragraf).
            paragraf_id = f"{ledd.lov_id}/§{ledd.paragraf}"
            henv = await (await conn.execute(
                "SELECT fra, til, til_type, type, kilde, sikkerhet, "
                "       CASE WHEN fra = %(id)s THEN 'ut' ELSE 'inn' END AS retning "
                "FROM henvisning WHERE fra = %(id)s OR til = %(id)s OR til = %(par)s "
                "ORDER BY retning DESC, fra, til", {"id": ledd.id, "par": paragraf_id})).fetchall()
        ledd.nabo_ledd = [Naboledd(**n) for n in naboer]
        ledd.henvisninger = [Henvisning(**h) for h in henv]
        return ledd
