"""Lagring for review/: steg_resultat, kjoring, kontrakt/klausul, funn/sitat og oppslag av ledd.

`PgLager` skriver til Postgres-tabellene i ingest/skjema.sql (contracts/lagring.yaml), så api/ kan
lese kjøringer og funn. `MinneLager` brukes i testene.

AVVIK: `pg` står ikke i review sin kan_kalle i docs/moduler.yaml, men docs §3 sier at aktivitetene
skriver steg_resultat. review bruker derfor psycopg direkte; forslaget om å legge pg til review står i
docs/kontraktsendringer/003-review-avhengigheter.md.

Tillegg til lagring.yaml i kjoring (også i ingest/skjema.sql): klausuler, ferdige (fremdrift) og
docx_ref (sti til .docx med kommentarer).
"""
from __future__ import annotations

import json
import threading
from typing import Protocol

TILLEGG_SQL = """
ALTER TABLE kjoring ADD COLUMN IF NOT EXISTS klausuler integer NOT NULL DEFAULT 0;
ALTER TABLE kjoring ADD COLUMN IF NOT EXISTS ferdige integer NOT NULL DEFAULT 0;
ALTER TABLE kjoring ADD COLUMN IF NOT EXISTS docx_ref text;
"""


class Lager(Protocol):
    def hent_steg(self, kjoring_id: str, steg: str, nokkel: str) -> dict | None: ...
    def lagre_steg(self, kjoring_id: str, steg: str, nokkel: str, payload: dict,
                   funn: list[dict] | None = None, erstatt_klausul: tuple[str | None] | None = None) -> None:
        """Lagrer resultatet. Med funn: sletter først funnene for klausulen i erstatt_klausul
        (None i tuppelen = mangler) og skriver funn og sitater i samme transaksjon."""
    def oppdater_kjoring(self, tilstand: dict) -> None: ...
    def lagre_kontrakt(self, kontrakt: dict) -> None: ...
    def hent_funn(self, kjoring_id: str) -> list[dict]: ...
    def sett_funnstatus(self, vurderinger: dict[str, dict]) -> None: ...
    def sett_docx_ref(self, kjoring_id: str, docx_ref: str) -> None: ...
    def hent_ledd(self, ledd_id: str) -> dict | None: ...


def _kjoring_rad(t: dict) -> dict:
    f = t.get("fremdrift") or {}
    return {"id": t["id"], "kontrakt_id": t.get("kontrakt_id") or None, "status": t["status"],
            "startet": t.get("startet"), "ferdig": t.get("ferdig"), "kostnad_usd": t.get("kostnad_usd") or 0,
            "feil": t.get("feil"), "klausuler": f.get("klausuler", 0), "ferdige": f.get("ferdige", 0)}


class MinneLager:
    """Lager i minnet, med samme oppførsel som PgLager. For tester."""

    def __init__(self, ledd: dict[str, dict] | None = None) -> None:
        self.steg: dict[tuple[str, str, str], dict] = {}
        self.kjoringer: dict[str, dict] = {}
        self.kontrakter: dict[str, dict] = {}
        self.funn: dict[str, dict] = {}
        self.ledd = dict(ledd or {})
        self._las = threading.Lock()

    def hent_steg(self, kjoring_id, steg, nokkel):
        with self._las:
            p = self.steg.get((kjoring_id, steg, nokkel))
        return json.loads(json.dumps(p)) if p is not None else None

    def lagre_steg(self, kjoring_id, steg, nokkel, payload, funn=None, erstatt_klausul=None):
        with self._las:
            if erstatt_klausul is not None:
                for fid in [i for i, f in self.funn.items()
                            if f["kjoring_id"] == kjoring_id and f.get("klausul_id") == erstatt_klausul[0]]:
                    del self.funn[fid]
            for f in funn or []:
                self.funn[f["id"]] = json.loads(json.dumps(f))
            self.steg[(kjoring_id, steg, nokkel)] = json.loads(json.dumps(payload))

    def oppdater_kjoring(self, tilstand):
        with self._las:
            rad = _kjoring_rad(tilstand)
            rad["docx_ref"] = self.kjoringer.get(rad["id"], {}).get("docx_ref")
            self.kjoringer[rad["id"]] = rad

    def lagre_kontrakt(self, kontrakt):
        with self._las:
            self.kontrakter[kontrakt["id"]] = kontrakt

    def hent_funn(self, kjoring_id):
        with self._las:
            return [json.loads(json.dumps(f)) for f in self.funn.values() if f["kjoring_id"] == kjoring_id]

    def sett_funnstatus(self, vurderinger):
        with self._las:
            for fid, v in vurderinger.items():
                if fid in self.funn:
                    self.funn[fid]["status"] = v["status"]

    def sett_docx_ref(self, kjoring_id, docx_ref):
        with self._las:
            self.kjoringer.setdefault(kjoring_id, {"id": kjoring_id})["docx_ref"] = docx_ref

    def hent_ledd(self, ledd_id):
        return self.ledd.get(ledd_id)


class PgLager:
    """Postgres via psycopg, med en tilkoblingspool (aktivitetene kjører i tråder)."""

    def __init__(self, url: str, maks: int = 8) -> None:
        from psycopg_pool import ConnectionPool

        self._pool = ConnectionPool(url, min_size=1, max_size=maks, open=True)
        with self._pool.connection() as c:
            c.execute(TILLEGG_SQL)

    def lukk(self) -> None:
        self._pool.close()

    def hent_steg(self, kjoring_id, steg, nokkel):
        with self._pool.connection() as c:
            r = c.execute("SELECT payload FROM steg_resultat WHERE kjoring_id=%s AND steg=%s AND nokkel=%s",
                          (kjoring_id, steg, nokkel)).fetchone()
        return r[0] if r else None

    def lagre_steg(self, kjoring_id, steg, nokkel, payload, funn=None, erstatt_klausul=None):
        from psycopg.types.json import Jsonb

        with self._pool.connection() as c, c.transaction():
            if erstatt_klausul is not None:
                c.execute("DELETE FROM funn WHERE kjoring_id=%s AND klausul_id IS NOT DISTINCT FROM %s",
                          (kjoring_id, erstatt_klausul[0]))
            for f in funn or []:
                c.execute(
                    "INSERT INTO funn (id, kjoring_id, klausul_id, type, begrep, vurdering, alvorlighet, begrunnelse,"
                    " forslag_tekst, avgjort_av, status, promptversjon)"
                    " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (f["id"], f["kjoring_id"], f.get("klausul_id"), f["type"], f["begrep"], f["vurdering"],
                     f["alvorlighet"], f["begrunnelse"], f.get("forslag_tekst"), f["avgjort_av"], f["status"],
                     f.get("promptversjon")))
                for s in f.get("sitater") or []:
                    v = s.get("verifisering") or {}
                    c.execute("INSERT INTO sitat (funn_id, ledd_id, tekst, ordrett, status) VALUES (%s,%s,%s,%s,%s)",
                              (f["id"], s["ledd_id"], s["tekst"], v.get("ordrett"), v.get("status") or "uverifisert"))
            c.execute("INSERT INTO steg_resultat (kjoring_id, steg, nokkel, payload) VALUES (%s,%s,%s,%s)"
                      " ON CONFLICT (kjoring_id, steg, nokkel) DO UPDATE SET payload = EXCLUDED.payload",
                      (kjoring_id, steg, nokkel, Jsonb(payload)))

    def oppdater_kjoring(self, tilstand):
        r = _kjoring_rad(tilstand)
        with self._pool.connection() as c:
            c.execute(
                "INSERT INTO kjoring (id, kontrakt_id, status, startet, ferdig, kostnad_usd, feil, klausuler, ferdige)"
                " VALUES (%(id)s, %(kontrakt_id)s, %(status)s, COALESCE(%(startet)s::timestamptz, now()), %(ferdig)s,"
                " %(kostnad_usd)s, %(feil)s, %(klausuler)s, %(ferdige)s)"
                " ON CONFLICT (id) DO UPDATE SET kontrakt_id = COALESCE(EXCLUDED.kontrakt_id, kjoring.kontrakt_id),"
                " status = EXCLUDED.status, ferdig = EXCLUDED.ferdig, kostnad_usd = EXCLUDED.kostnad_usd,"
                " feil = EXCLUDED.feil, klausuler = EXCLUDED.klausuler, ferdige = EXCLUDED.ferdige", r)

    def lagre_kontrakt(self, kontrakt):
        with self._pool.connection() as c, c.transaction():
            c.execute("INSERT INTO kontrakt (id, filnavn, sha256, type) VALUES (%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING",
                      (kontrakt["id"], kontrakt["filnavn"], kontrakt["sha256"], kontrakt["type"]))
            for k in kontrakt.get("klausuler") or []:
                c.execute("INSERT INTO klausul (id, kontrakt_id, nummer, overskrift, tekst, sti, fra_avsnitt, til_avsnitt)"
                          " VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING",
                          (k["id"], kontrakt["id"], k["nummer"], k.get("overskrift"), k["tekst"], k.get("sti") or [],
                           k["anker"]["fra_avsnitt"], k["anker"]["til_avsnitt"]))

    def hent_funn(self, kjoring_id):
        with self._pool.connection() as c:
            rader = c.execute(
                "SELECT id, kjoring_id, klausul_id, type, begrep, vurdering, alvorlighet, begrunnelse, forslag_tekst,"
                " avgjort_av, status, promptversjon FROM funn WHERE kjoring_id=%s ORDER BY klausul_id NULLS FIRST, id",
                (kjoring_id,)).fetchall()
            sitater: dict[str, list] = {}
            for fid, ledd_id, tekst, ordrett, status in c.execute(
                    "SELECT s.funn_id, s.ledd_id, s.tekst, s.ordrett, s.status FROM sitat s JOIN funn f ON f.id = s.funn_id"
                    " WHERE f.kjoring_id=%s", (kjoring_id,)).fetchall():
                sitater.setdefault(fid, []).append({"ledd_id": ledd_id, "tekst": tekst, "ordrett": ordrett,
                                                    "status": status})
        navn = ["id", "kjoring_id", "klausul_id", "type", "begrep", "vurdering", "alvorlighet", "begrunnelse",
                "forslag_tekst", "avgjort_av", "status", "promptversjon"]
        return [{**dict(zip(navn, r, strict=True)), "sitater": sitater.get(r[0], [])} for r in rader]

    def sett_funnstatus(self, vurderinger):
        with self._pool.connection() as c, c.transaction():
            for fid, v in vurderinger.items():
                c.execute("UPDATE funn SET status=%s WHERE id=%s", (v["status"], fid))

    def sett_docx_ref(self, kjoring_id, docx_ref):
        with self._pool.connection() as c:
            c.execute("UPDATE kjoring SET docx_ref=%s WHERE id=%s", (docx_ref, kjoring_id))

    def hent_ledd(self, ledd_id):
        with self._pool.connection() as c:
            r = c.execute("SELECT l.id, l.lov_id, v.kort, l.paragraf, l.ledd_nr, l.tekst, l.url,"
                          " ARRAY(SELECT begrep_id FROM begrep_ledd b WHERE b.ledd_id = l.id ORDER BY 1)"
                          " FROM ledd l JOIN lov v ON v.id = l.lov_id WHERE l.id=%s", (ledd_id,)).fetchone()
        if not r:
            return None
        return dict(zip(["id", "lov_id", "lov_kort", "paragraf", "ledd_nr", "tekst", "url", "begreper"], r, strict=True))


class PgSvarcache:
    """Modellsvar i modell_cache (docs §10), for både decision.SvarCache og llm.Svarcache.

    decision kaller hent(modell, nokkel) og lagre(modell, nokkel, svar); llm kaller hent(nokkel) og
    lagre(nokkel, modell, svar), der nøkkelen allerede inneholder modellen. form velger hvilken.
    """

    def __init__(self, lager: PgLager, form: str) -> None:
        if form not in ("decision", "llm"):
            raise ValueError(form)
        self._pool = lager._pool
        self._form = form

    def hent(self, *args: str) -> dict | None:
        with self._pool.connection() as c:
            if self._form == "decision":
                r = c.execute("SELECT svar FROM modell_cache WHERE modell=%s AND prompt_hash=%s", args).fetchone()
            else:
                r = c.execute("SELECT svar FROM modell_cache WHERE prompt_hash=%s LIMIT 1", args).fetchone()
        return r[0] if r else None

    def lagre(self, a: str, b: str, svar: dict) -> None:
        from psycopg.types.json import Jsonb

        modell, nokkel = (a, b) if self._form == "decision" else (b, a)
        with self._pool.connection() as c:
            c.execute("INSERT INTO modell_cache (modell, prompt_hash, svar) VALUES (%s,%s,%s)"
                      " ON CONFLICT (modell, prompt_hash) DO UPDATE SET svar = EXCLUDED.svar",
                      (modell, nokkel, Jsonb(svar)))
