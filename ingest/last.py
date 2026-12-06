"""Lasting til lagrene etter contracts/lagring.yaml. Hvert steg er idempotent.

Postgres er fasiten. OpenSearch og Neo4j bygges fra det samme datasettet (Datasett) og kan
alltid bygges på nytt. ingest/ eier lov, ledd, henvisning, konstant og begrep_ledd i Postgres,
indeksen `ledd` i OpenSearch og nodene Lov, Paragraf, Ledd og kantene HAR, HENVISER_TIL,
REGULERER og BREDERE i Neo4j. Begrep-noder slettes aldri (andre kan henge GJELDER på dem).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ingest.begreper import Begrep, begrep_ledd, les_begreper
from ingest.henvisninger import Henvisning, finn_henvisninger
from ingest.konstanter import KONSTANTER, kontroller
from ingest.lovdata import ARKIV_FIL, LOVER, hent_arkiv, lag_ledd_id, lag_paragraf_id, les_lovene, lov_url, lovdata_url

SKJEMA = Path(__file__).with_name("skjema.sql")
INDEKS = "ledd"
DIMENSJON = 1024
EMBEDDING_BATCH = 64


# --- datasettet ------------------------------------------------------------------------------

def normaliser(tekst: str) -> str:
    """tekst_norm: samme normalisering som kildekontrollen (docs/kontrakter.md §4):
    mellomrom, anførselstegn og bindestreker. Ikke små bokstaver."""
    t = unicodedata.normalize("NFC", tekst)
    t = re.sub(r"[«»“”„‟″]", '"', t)
    t = re.sub(r"[‘’‚‛′]", "'", t)
    t = re.sub(r"[‐‑‒–—―−]", "-", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class LeddRad:
    id: str
    lov_id: str
    lov_kort: str
    paragraf: str
    ledd_nr: int
    tekst: str
    tekst_norm: str
    url: str
    paragraf_tittel: str
    rekkefolge: int
    begreper: list[str] = field(default_factory=list)


@dataclass
class Datasett:
    lover: list[dict]
    ledd: list[LeddRad]
    henvisninger: list[Henvisning]
    henvisninger_utenfor: int
    henvisninger_uten_maal: int
    begreper: list[Begrep]
    begrep_ledd: list[tuple[str, str, str]]
    hentet: datetime


def bygg_datasett(arkiv: Path | None = None) -> Datasett:
    arkiv = arkiv or hent_arkiv()
    hentet = datetime.fromtimestamp(arkiv.stat().st_mtime, tz=UTC)
    lover, ledd = [], []
    for kilde, lov in les_lovene(arkiv):
        lover.append({"id": kilde.id, "kort": kilde.kort, "tittel": lov.tittel, "url": lov_url(kilde.id)})
        for i, x in enumerate(lov.ledd):
            ledd.append(LeddRad(lag_ledd_id(x.lov_id, x.paragraf, x.ledd_nr), x.lov_id, kilde.kort, x.paragraf,
                                x.ledd_nr, x.tekst, normaliser(x.tekst), lovdata_url(x.lov_id, x.paragraf),
                                x.paragraf_tittel, i))
    ider = {x.id for x in ledd}
    if len(ider) != len(ledd):
        raise ValueError("Duplikate ledd-ID-er i lovteksten")
    paragrafer_i: dict[str, set[str]] = defaultdict(set)
    ledd_i: dict[tuple[str, str], list[int]] = defaultdict(list)
    for x in ledd:
        paragrafer_i[x.lov_id].add(x.paragraf)
        ledd_i[(x.lov_id, x.paragraf)].append(x.ledd_nr)
    paragraf_ider = {lag_paragraf_id(lov, p) for lov, ps in paragrafer_i.items() for p in ps}

    henvisninger, utenfor, uten_maal = [], 0, 0
    for x in ledd:
        hs, u = finn_henvisninger(x.lov_id, x.paragraf, x.ledd_nr, x.tekst, paragrafer_i)
        utenfor += u
        for h in hs:
            if h.til in ider or h.til in paragraf_ider:
                henvisninger.append(h)
            else:
                uten_maal += 1

    kontroller({x.id: x.tekst for x in ledd})
    begreper = les_begreper()
    bl = begrep_ledd(begreper, ledd_i)
    per_ledd: dict[str, list[str]] = defaultdict(list)
    for b, ledd_id, _ in bl:
        per_ledd[ledd_id].append(b)
    for x in ledd:
        x.begreper = sorted(per_ledd.get(x.id, []))
    return Datasett(lover, ledd, henvisninger, utenfor, uten_maal, begreper, bl, hentet)


# --- Postgres ----------------------------------------------------------------------------------

def last_postgres(d: Datasett, url: str) -> dict:
    import psycopg

    lov_ider = [lov["id"] for lov in d.lover]
    with psycopg.connect(url) as con, con.cursor() as cur:
        cur.execute(SKJEMA.read_text(encoding="utf-8"))
        cur.executemany(
            """INSERT INTO lov (id, kort, tittel, url, hentet) VALUES (%(id)s, %(kort)s, %(tittel)s, %(url)s, %(hentet)s)
               ON CONFLICT (id) DO UPDATE SET kort = EXCLUDED.kort, tittel = EXCLUDED.tittel,
                 url = EXCLUDED.url, hentet = EXCLUDED.hentet""",
            [{**lov, "hentet": d.hentet} for lov in d.lover])
        # Ledd som ikke lenger finnes i loven, går ut (med henvisninger, begrep_ledd og konstanter
        # som peker på dem, via ON DELETE CASCADE). Bare for lovene ingest laster.
        cur.execute("DELETE FROM ledd WHERE lov_id = ANY(%s) AND NOT (id = ANY(%s))",
                    (lov_ider, [x.id for x in d.ledd]))
        slettet_ledd = cur.rowcount
        cur.executemany(
            """INSERT INTO ledd (id, lov_id, paragraf, ledd_nr, tekst, tekst_norm, url, paragraf_tittel, rekkefolge)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (id) DO UPDATE SET lov_id = EXCLUDED.lov_id, paragraf = EXCLUDED.paragraf,
                 ledd_nr = EXCLUDED.ledd_nr, tekst = EXCLUDED.tekst, tekst_norm = EXCLUDED.tekst_norm,
                 url = EXCLUDED.url, paragraf_tittel = EXCLUDED.paragraf_tittel, rekkefolge = EXCLUDED.rekkefolge""",
            [(x.id, x.lov_id, x.paragraf, x.ledd_nr, x.tekst, x.tekst_norm, x.url, x.paragraf_tittel, x.rekkefolge)
             for x in d.ledd])
        cur.execute("DELETE FROM henvisning WHERE kilde = 'regex'")
        cur.executemany(
            "INSERT INTO henvisning (fra, til, til_type, type, kilde, sikkerhet) VALUES (%s, %s, %s, %s, %s, %s)",
            [(h.fra, h.til, h.til_type, h.type, h.kilde, h.sikkerhet) for h in d.henvisninger])
        cur.execute("DELETE FROM begrep_ledd WHERE kilde = 'manuelt'")
        cur.executemany("INSERT INTO begrep_ledd (begrep_id, ledd_id, kilde) VALUES (%s, %s, %s)", d.begrep_ledd)
        cur.execute("DELETE FROM konstant WHERE id LIKE 'LOV.%'")
        cur.executemany(
            "INSERT INTO konstant (id, verdi, enhet, ledd_id, beskrivelse, belegg) VALUES (%s, %s, %s, %s, %s, %s)",
            [(k.id, k.verdi, k.enhet, k.ledd_id, k.beskrivelse, k.belegg) for k in KONSTANTER])
        con.commit()
        tall = {}
        for t in ("lov", "ledd", "henvisning", "begrep_ledd", "konstant"):
            cur.execute(f"SELECT count(*) FROM {t}")
            tall[t] = cur.fetchone()[0]
        tall["slettet_ledd"] = slettet_ledd
        return tall


# --- embeddings (Opper) ------------------------------------------------------------------------

def embedding_tekst(x: LeddRad) -> str:
    tittel = f" {x.paragraf_tittel}" if x.paragraf_tittel else ""
    return f"{x.lov_kort} § {x.paragraf}{tittel} ({x.ledd_nr}): {x.tekst}"


def embeddings(tekster: list[str], *, base_url: str, modell: str, nokkel: str, pg_url: str | None) -> tuple[list, float]:
    """Vektorer for tekstene. Svar caches i Postgres (modell_cache) på (modell, sha256(tekst)),
    så en ny kjøring ikke koster noe. Gir (vektorer, kostnad i USD fra x-opper-cost)."""
    hasher = [hashlib.sha256(t.encode()).hexdigest() for t in tekster]
    cache: dict[str, list[float]] = {}
    con = None
    if pg_url:
        import psycopg
        con = psycopg.connect(pg_url)
        with con.cursor() as cur:
            cur.execute("SELECT prompt_hash, svar FROM modell_cache WHERE modell = %s AND prompt_hash = ANY(%s)",
                        (modell, hasher))
            cache = {h: v for h, v in cur.fetchall()}
    mangler = [i for i, h in enumerate(hasher) if h not in cache]
    kostnad = 0.0
    with httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {nokkel}"}, timeout=120) as http:
        for start in range(0, len(mangler), EMBEDDING_BATCH):
            biter = mangler[start:start + EMBEDDING_BATCH]
            for forsok in range(3):
                r = http.post("/v3/compat/embeddings", json={"model": modell, "input": [tekster[i] for i in biter]})
                if r.status_code < 500 and r.status_code != 429:
                    break
                time.sleep(2 ** forsok)
            if r.status_code != 200:
                raise RuntimeError(f"Opper embeddings svarte {r.status_code}: {r.text[:300]}")
            pris = float(r.headers.get("x-opper-cost", 0) or 0)
            kostnad += pris
            data = sorted(r.json()["data"], key=lambda e: e["index"])
            if len(data) != len(biter):
                raise RuntimeError(f"Opper ga {len(data)} vektorer for {len(biter)} tekster")
            rader = []
            for i, e in zip(biter, data, strict=True):
                if len(e["embedding"]) != DIMENSJON:
                    raise RuntimeError(f"Vektoren har {len(e['embedding'])} dimensjoner, ventet {DIMENSJON}")
                cache[hasher[i]] = e["embedding"]
                rader.append((modell, hasher[i], json.dumps(e["embedding"]), pris / len(biter)))
            if con:
                with con.cursor() as cur:
                    cur.executemany(
                        """INSERT INTO modell_cache (modell, prompt_hash, svar, kostnad_usd) VALUES (%s, %s, %s, %s)
                           ON CONFLICT (modell, prompt_hash) DO NOTHING""", rader)
                con.commit()
    if con:
        con.close()
    return [cache[h] for h in hasher], kostnad


# --- OpenSearch --------------------------------------------------------------------------------

def indeks_definisjon(modell: str) -> dict:
    """Indeksen `ledd` etter lagring.yaml: seks felter, norwegian analyzer, knn_vector 1024."""
    return {
        "settings": {"index": {"knn": True, "number_of_shards": 1, "number_of_replicas": 0}},
        "mappings": {
            "_meta": {"embedding_modell": modell, "kilde": "ingest/", "dimensjon": DIMENSJON},
            "properties": {
                "id": {"type": "keyword"},
                "lov_kort": {"type": "keyword"},
                "paragraf": {"type": "keyword"},
                "begreper": {"type": "keyword"},
                "tekst": {"type": "text", "analyzer": "norwegian"},
                "vektor": {"type": "knn_vector", "dimension": DIMENSJON,
                           "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"}},
            },
        },
    }


def last_opensearch(d: Datasett, vektorer: list, url: str, modell: str) -> int:
    """Bygger indeksen på nytt (slett og opprett), så den alltid speiler Postgres."""
    from opensearchpy import OpenSearch, helpers

    klient = OpenSearch(url, timeout=120)
    if klient.indices.exists(index=INDEKS):
        klient.indices.delete(index=INDEKS)
    klient.indices.create(index=INDEKS, body=indeks_definisjon(modell))
    handlinger = ({"_index": INDEKS, "_id": x.id, "_source": {
        "id": x.id, "lov_kort": x.lov_kort, "paragraf": x.paragraf, "begreper": x.begreper,
        "tekst": x.tekst, "vektor": v}} for x, v in zip(d.ledd, vektorer, strict=True))
    helpers.bulk(klient, handlinger, chunk_size=200, raise_on_error=True)
    klient.indices.refresh(index=INDEKS)
    return int(klient.count(index=INDEKS)["count"])


# --- Neo4j -------------------------------------------------------------------------------------

def last_neo4j(d: Datasett, url: str, bruker: str, passord: str) -> dict:
    from neo4j import GraphDatabase

    kort = {lov["id"]: lov["kort"] for lov in d.lover}
    paragrafer = {}
    for x in d.ledd:
        pid = lag_paragraf_id(x.lov_id, x.paragraf)
        paragrafer.setdefault(pid, {"id": pid, "lov_id": x.lov_id, "lov_kort": x.lov_kort, "paragraf": x.paragraf,
                                    "tittel": x.paragraf_tittel, "url": x.url})
    ledd = [{"id": x.id, "lov_id": x.lov_id, "lov_kort": x.lov_kort, "paragraf": x.paragraf, "ledd_nr": x.ledd_nr,
             "url": x.url, "paragraf_id": lag_paragraf_id(x.lov_id, x.paragraf)} for x in d.ledd]
    begreper = [{"id": b.id, "pref_label": b.pref_label, "alt_labels": b.alt_labels, "pakrevd_i": b.pakrevd_i,
                 "bredere": b.bredere} for b in d.begreper]
    henv = [{"fra": h.fra, "til": h.til, "til_type": h.til_type, "type": h.type, "kilde": h.kilde,
             "sikkerhet": h.sikkerhet} for h in d.henvisninger]
    regulerer = [{"begrep": b, "ledd": ledd_id, "kilde": k} for b, ledd_id, k in d.begrep_ledd]

    with GraphDatabase.driver(url, auth=(bruker, passord)) as driver:
        with driver.session() as s:
            for etikett in ("Lov", "Paragraf", "Ledd", "Begrep"):
                s.run(f"CREATE CONSTRAINT {etikett.lower()}_id IF NOT EXISTS FOR (n:{etikett}) REQUIRE n.id IS UNIQUE")

        def skriv(tx):
            # Kantene ingest eier, fjernes og legges inn på nytt. Noder slås sammen på id.
            tx.run("MATCH (:Lov)-[r:HAR]->(:Paragraf) DELETE r")
            tx.run("MATCH (:Paragraf)-[r:HAR]->(:Ledd) DELETE r")
            tx.run("MATCH (:Ledd)-[r:HENVISER_TIL]->() DELETE r")
            tx.run("MATCH (:Ledd)-[r:REGULERER]->(:Begrep) DELETE r")
            tx.run("MATCH (:Begrep)-[r:BREDERE]->(:Begrep) DELETE r")
            tx.run("MATCH (n:Ledd) WHERE NOT n.id IN $ider DETACH DELETE n", ider=[x["id"] for x in ledd])
            tx.run("MATCH (n:Paragraf) WHERE NOT n.id IN $ider DETACH DELETE n", ider=list(paragrafer))
            tx.run("MATCH (n:Lov) WHERE NOT n.id IN $ider DETACH DELETE n", ider=list(kort))
            tx.run("""UNWIND $rader AS r MERGE (n:Lov {id: r.id})
                      SET n.kort = r.kort, n.tittel = r.tittel, n.url = r.url""", rader=d.lover)
            tx.run("""UNWIND $rader AS r MERGE (p:Paragraf {id: r.id})
                      SET p.lov_id = r.lov_id, p.lov_kort = r.lov_kort, p.paragraf = r.paragraf,
                          p.tittel = r.tittel, p.url = r.url
                      WITH p, r MATCH (l:Lov {id: r.lov_id}) MERGE (l)-[:HAR]->(p)""", rader=list(paragrafer.values()))
            tx.run("""UNWIND $rader AS r MERGE (n:Ledd {id: r.id})
                      SET n.lov_id = r.lov_id, n.lov_kort = r.lov_kort, n.paragraf = r.paragraf,
                          n.ledd_nr = r.ledd_nr, n.url = r.url
                      WITH n, r MATCH (p:Paragraf {id: r.paragraf_id}) MERGE (p)-[:HAR]->(n)""", rader=ledd)
            tx.run("""UNWIND $rader AS r MERGE (b:Begrep {id: r.id})
                      SET b.pref_label = r.pref_label, b.alt_labels = r.alt_labels, b.pakrevd_i = r.pakrevd_i""",
                   rader=begreper)
            tx.run("""UNWIND $rader AS r MATCH (b:Begrep {id: r.id}), (o:Begrep {id: r.bredere})
                      MERGE (b)-[:BREDERE]->(o)""", rader=[b for b in begreper if b["bredere"]])
            tx.run("""UNWIND $rader AS r MATCH (a:Ledd {id: r.fra}), (b:Ledd {id: r.til})
                      CREATE (a)-[:HENVISER_TIL {type: r.type, kilde: r.kilde, sikkerhet: r.sikkerhet}]->(b)""",
                   rader=[h for h in henv if h["til_type"] == "ledd"])
            tx.run("""UNWIND $rader AS r MATCH (a:Ledd {id: r.fra}), (b:Paragraf {id: r.til})
                      CREATE (a)-[:HENVISER_TIL {type: r.type, kilde: r.kilde, sikkerhet: r.sikkerhet}]->(b)""",
                   rader=[h for h in henv if h["til_type"] == "paragraf"])
            tx.run("""UNWIND $rader AS r MATCH (l:Ledd {id: r.ledd}), (b:Begrep {id: r.begrep})
                      MERGE (l)-[:REGULERER {kilde: r.kilde}]->(b)""", rader=regulerer)

        with driver.session() as s:
            s.execute_write(skriv)
            noder = {r["etikett"]: r["n"] for r in s.run(
                "MATCH (n) UNWIND labels(n) AS etikett RETURN etikett, count(*) AS n")}
            kanter = {r["type"]: r["n"] for r in s.run(
                "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n")}
    return {"noder": noder, "kanter": kanter}


__all__ = ["ARKIV_FIL", "LOVER", "Datasett", "bygg_datasett", "embedding_tekst", "embeddings", "indeks_definisjon",
           "last_neo4j", "last_opensearch", "last_postgres", "normaliser"]
