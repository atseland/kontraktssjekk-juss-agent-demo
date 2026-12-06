"""Lesing og skriving i Postgres for kjøringer, funn, kontrakter og eval (contracts/lagring.yaml).

Tabellene fylles av review/ og eval/. Det api/ ikke kan lese fra tabellene:
  - `Sitat.verifisering`: tabellen sitat har bare `ordrett` og `status`, ikke Jev-beslutningen
    (`stotter`). Feltet utelates (det er valgfritt).
  - `Funn.regelbrudd`: ingen tabell. Utelates.
  - kommentaren i PATCH /funn: ingen kolonne. Den går bare med signalet til workflowen.
"""
from __future__ import annotations

import json
from pathlib import Path

from psycopg import AsyncConnection

from .modeller import Anker, EvalRapport, Funn, Klausul, Kontrakt, Sitat

_FUNN_KOLONNER = ("id, kjoring_id, klausul_id, type, begrep, vurdering, alvorlighet, begrunnelse, "
                  "forslag_tekst, avgjort_av, status")


async def opprett_kjoring(conn: AsyncConnection, kjoring_id: str) -> None:
    await conn.execute("INSERT INTO kjoring (id, kontrakt_id, status) VALUES (%s, NULL, 'mottatt')", (kjoring_id,))


async def marker_feilet(conn: AsyncConnection, kjoring_id: str, feil: str) -> None:
    await conn.execute("UPDATE kjoring SET status = 'feilet', feil = %s, ferdig = now() WHERE id = %s",
                       (feil, kjoring_id))


async def hent_kjoring(conn: AsyncConnection, kjoring_id: str) -> dict | None:
    return await (await conn.execute(
        "SELECT id, kontrakt_id, status, startet, ferdig, kostnad_usd, feil FROM kjoring WHERE id = %s",
        (kjoring_id,))).fetchone()


async def antall_klausuler(conn: AsyncConnection, kontrakt_id: str | None) -> int:
    if not kontrakt_id:
        return 0
    rad = await (await conn.execute("SELECT count(*) AS n FROM klausul WHERE kontrakt_id = %s",
                                    (kontrakt_id,))).fetchone()
    return int(rad["n"])


async def _sitater(conn: AsyncConnection, funn_ider: list[str]) -> dict[str, list[Sitat]]:
    ut: dict[str, list[Sitat]] = {i: [] for i in funn_ider}
    if not funn_ider:
        return ut
    rader = await (await conn.execute(
        "SELECT funn_id, ledd_id, tekst FROM sitat WHERE funn_id = ANY(%s) ORDER BY funn_id, ledd_id",
        (funn_ider,))).fetchall()
    for r in rader:
        # model_construct: et uverifisert sitat kan ha en ledd_id som ikke følger mønsteret.
        ut[r["funn_id"]].append(Sitat.model_construct(ledd_id=r["ledd_id"], tekst=r["tekst"], verifisering=None))
    return ut


async def list_funn(conn: AsyncConnection, kjoring_id: str, status: list[str] | None,
                    alvorlighet: list[str] | None) -> list[Funn]:
    sql = f"SELECT {_FUNN_KOLONNER} FROM funn WHERE kjoring_id = %s"
    param: list = [kjoring_id]
    if status:
        sql += " AND status = ANY(%s)"
        param.append(status)
    if alvorlighet:
        sql += " AND alvorlighet = ANY(%s)"
        param.append(alvorlighet)
    # Høy alvorlighet først, så i klausulrekkefølge (mangler sist).
    sql += (" ORDER BY CASE alvorlighet WHEN 'hoy' THEN 0 WHEN 'middels' THEN 1 ELSE 2 END, "
            "klausul_id NULLS LAST, id")
    rader = await (await conn.execute(sql, param)).fetchall()
    sitater = await _sitater(conn, [r["id"] for r in rader])
    return [Funn(**r, sitater=sitater[r["id"]]) for r in rader]


async def hent_funn(conn: AsyncConnection, funn_id: str) -> Funn | None:
    rad = await (await conn.execute(f"SELECT {_FUNN_KOLONNER} FROM funn WHERE id = %s", (funn_id,))).fetchone()
    if rad is None:
        return None
    return Funn(**rad, sitater=(await _sitater(conn, [funn_id]))[funn_id])


async def oppdater_funnstatus(conn: AsyncConnection, funn_id: str, status: str) -> str | None:
    """Setter status og gir kjoring_id, eller None hvis funnet ikke finnes."""
    rad = await (await conn.execute("UPDATE funn SET status = %s WHERE id = %s RETURNING kjoring_id",
                                    (status, funn_id))).fetchone()
    return rad["kjoring_id"] if rad else None


async def hent_kontrakt(conn: AsyncConnection, kontrakt_id: str) -> Kontrakt | None:
    rad = await (await conn.execute("SELECT id, filnavn, sha256, type FROM kontrakt WHERE id = %s",
                                    (kontrakt_id,))).fetchone()
    if rad is None:
        return None
    klausuler = await (await conn.execute(
        "SELECT id, nummer, overskrift, tekst, sti, fra_avsnitt, til_avsnitt FROM klausul "
        "WHERE kontrakt_id = %s ORDER BY fra_avsnitt, id", (kontrakt_id,))).fetchall()
    return Kontrakt(**rad, klausuler=[
        Klausul(id=k["id"], nummer=k["nummer"], overskrift=k["overskrift"], tekst=k["tekst"], sti=list(k["sti"] or []),
                anker=Anker(fra_avsnitt=k["fra_avsnitt"], til_avsnitt=k["til_avsnitt"]))
        for k in klausuler])


async def hent_docx_ref(conn: AsyncConnection, kjoring_id: str) -> str | None:
    """docx_ref fra steg_resultat (skriv_docx, nøkkel «kjoring»).

    Antakelse [docs]: temporal.yaml sier bare at skriv_docx gir en streng. Payloaden leses derfor
    tolerant: en JSON-streng, eller et objekt med docx_ref, ref, sti eller resultat.
    """
    rad = await (await conn.execute(
        "SELECT payload FROM steg_resultat WHERE kjoring_id = %s AND steg = 'skriv_docx' AND nokkel = 'kjoring'",
        (kjoring_id,))).fetchone()
    if rad is None:
        return None
    payload = rad["payload"]
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        for n in ("docx_ref", "ref", "sti", "resultat"):
            if isinstance(payload.get(n), str):
                return payload[n]
    return None


async def siste_eval(conn: AsyncConnection) -> EvalRapport | None:
    rad = await (await conn.execute("SELECT kjort, payload FROM eval_rapport ORDER BY kjort DESC, id DESC LIMIT 1")
                 ).fetchone()
    if rad is None:
        return None
    data = rad["payload"] if isinstance(rad["payload"], dict) else json.loads(rad["payload"])
    data = dict(data)
    data.setdefault("kjort", rad["kjort"])
    # docs §8 beskriver per_steg som et kart {steg: {presisjon, dekning}}; kontrakten som en liste.
    if isinstance(data.get("per_steg"), dict):
        data["per_steg"] = [{"steg": s, **v} for s, v in data["per_steg"].items()]
    return EvalRapport.model_validate(data)


def er_docx(sti: Path) -> bool:
    return sti.suffix.lower() == ".docx" and sti.is_file()
