"""GraphStore mot Neo4j (grafmodellen i contracts/lagring.yaml, lastet av ingest/). Bare lesing.

- `ledd_for_begrep`: ledd med `REGULERER` til begrepet, og til begreper det er smalere enn
  (`BREDERE`, inntil to steg). Direkte koblinger kommer først.
- `utvid`: følger kantene (i praksis `HENVISER_TIL`) ett steg per dybde, i begge retninger.
  `HENVISER_TIL` kan peke på en `Paragraf`; da tas leddene i paragrafen med (via `HAR`), og
  ledd som viser til paragrafen leddet står i, regnes som innkommende. Stien (`graf_sti`)
  inneholder bare LeddId-er: [startledd, …, funnet ledd].
- `pakrevde_begreper`: `Begrep`-nodene med typen i `pakrevd_i`. Bare Neo4j har `pakrevd_i`
  (Postgres har ingen begrepstabell); `bredere` er kanten `BREDERE`.
"""
from __future__ import annotations

from config import innstillinger
from retrieval.konstanter import NEO4J_RELASJONER
from schema.python.kontrakt import Begrep

# Høyst så mange naboer per ledd og steg. Ledd som mange viser til (f.eks. § 1), får ellers
# hundrevis av innkommende kanter.
MAKS_NABOER = 12

_LEDD_FOR_BEGREP = """
MATCH (b:Begrep) WHERE b.id IN $begreper
MATCH (b)-[:BREDERE*0..2]->(o:Begrep)<-[:REGULERER]-(l:Ledd)
WHERE size($lover) = 0 OR l.lov_id IN $lover
WITH l, min(CASE WHEN o = b THEN 0 ELSE 1 END) AS avstand
RETURN l.id AS id ORDER BY avstand, l.lov_id, l.paragraf, l.ledd_nr
"""

# Ett steg fra hvert ledd i $ider. retning 0: ut til ledd, 1: ut til leddene i en paragraf,
# 2: inn fra ledd, 3: inn fra ledd som viser til paragrafen. Kanttypen kan ikke være en parameter,
# så den filtreres med type(r) IN $kanter.
_ETT_STEG = """
UNWIND $ider AS fra
MATCH (s:Ledd {id: fra})-[r]->(m:Ledd) WHERE type(r) IN $kanter
RETURN fra, m.id AS til, 0 AS retning
UNION
UNWIND $ider AS fra
MATCH (s:Ledd {id: fra})-[r]->(:Paragraf)-[:HAR]->(m:Ledd) WHERE type(r) IN $kanter
RETURN fra, m.id AS til, 1 AS retning
UNION
UNWIND $ider AS fra
MATCH (s:Ledd {id: fra})<-[r]-(m:Ledd) WHERE type(r) IN $kanter
RETURN fra, m.id AS til, 2 AS retning
UNION
UNWIND $ider AS fra
MATCH (s:Ledd {id: fra})<-[:HAR]-(:Paragraf)<-[r]-(m:Ledd) WHERE type(r) IN $kanter
RETURN fra, m.id AS til, 3 AS retning
"""

_PAKREVDE = """
MATCH (b:Begrep) WHERE $type IN coalesce(b.pakrevd_i, [])
OPTIONAL MATCH (b)-[:BREDERE]->(o:Begrep)
RETURN b.id AS id, b.pref_label AS pref_label, b.alt_labels AS alt_labels, b.pakrevd_i AS pakrevd_i,
       head(collect(o.id)) AS bredere
ORDER BY id
"""


class Neo4jGraf:
    """GraphStore mot Neo4j. Lat: kobler seg ikke opp før første kall."""

    def __init__(self, *, url: str | None = None, bruker: str | None = None, passord: str | None = None) -> None:
        t = innstillinger()["tjenester"]
        self._url = url or t["neo4j_url"]
        self._auth = (bruker or t["neo4j_bruker"], passord or t["neo4j_passord"])
        self._driver = None

    def _kjor(self, cypher: str, **parametre) -> list[dict]:
        if self._driver is None:
            from neo4j import GraphDatabase

            self._driver = GraphDatabase.driver(self._url, auth=self._auth)
        poster, _, _ = self._driver.execute_query(cypher, parametre, routing_="r")
        return [p.data() for p in poster]

    def lukk(self) -> None:
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    # --- GraphStore ---------------------------------------------------------------------------

    def ledd_for_begrep(self, begreper: list[str], lover: list[str]) -> list[str]:
        if not begreper:
            return []
        return [r["id"] for r in self._kjor(_LEDD_FOR_BEGREP, begreper=list(begreper), lover=list(lover or []))]

    def utvid(self, ledd: list[str], kanter: list[str], dybde: int = 1) -> list[tuple[str, list[str]]]:
        ukjente = set(kanter) - set(NEO4J_RELASJONER)
        if ukjente:
            raise ValueError(f"Ukjente relasjonstyper: {sorted(ukjente)}")
        stier: dict[str, list[str]] = {i: [i] for i in dict.fromkeys(ledd)}
        funnet: dict[str, list[str]] = {}
        grense = list(stier)
        for _ in range(max(dybde, 0)):
            if not grense or not kanter:
                break
            naboer: dict[str, list[tuple[int, str]]] = {}
            for r in self._kjor(_ETT_STEG, ider=grense, kanter=list(kanter)):
                if r["til"] != r["fra"]:
                    naboer.setdefault(r["fra"], []).append((r["retning"], r["til"]))
            ny = []
            for fra in grense:
                for _, til in sorted(set(naboer.get(fra, [])))[:MAKS_NABOER]:
                    if til in stier:
                        continue
                    stier[til] = stier[fra] + [til]
                    funnet[til] = stier[til]
                    ny.append(til)
            grense = ny
        return list(funnet.items())

    def pakrevde_begreper(self, type: str) -> list[Begrep]:
        return [Begrep(id=r["id"], pref_label=r["pref_label"], alt_labels=list(r["alt_labels"] or []),
                       bredere=r["bredere"], pakrevd_i=list(r["pakrevd_i"] or []))
                for r in self._kjor(_PAKREVDE, type=type)]
