"""Fixtures for api/: egen testdatabase, falsk Temporal og validering mot OpenAPI-kontrakten.

Testene rører ikke den delte databasen `juss`. De lager en egen database på samme server
(`juss_api_test_<tilfeldig>`), kjører ingest/skjema.sql i den, legger inn et lite datasett og
sletter databasen etterpå. Er Postgres nede, hoppes testene over.
"""
from __future__ import annotations

import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from api import Avhengigheter, lag_app
from api.arbeidsflyt import FalskArbeidsflyt
from api.db import Database
from api.ledd import PostgresLeddkilde
from config import innstillinger

ROT = Path(__file__).resolve().parents[2]
KONTRAKT = yaml.safe_load((ROT / "contracts" / "api.openapi.yaml").read_text(encoding="utf-8"))

BUOFL = "LOV-1997-06-13-43"
LEDD_18_1 = f"{BUOFL}/§18/1"
LEDD_18_2 = f"{BUOFL}/§18/2"
LEDD_18_3 = f"{BUOFL}/§18/3"
LEDD_12_1 = f"{BUOFL}/§12/1"
TEKST_18_2 = "Dagmulkta skal vere 1 promille av det samla vederlaget, dersom ikkje høgare mulkt er avtalt."

KJORING_FERDIG = "01JF3K7Q2M8V4X6Z9B1C3D5E70"
KJORING_PAAGAAR = "01JF3K7Q2M8V4X6Z9B1C3D5E71"
KONTRAKT_ID = "01JF3K7Q2M8V4X6Z9B1C3D5E7G"
FUNN_1 = "01JF3K7Q2M8V4X6Z9B1C3D5E80"
FUNN_2 = "01JF3K7Q2M8V4X6Z9B1C3D5E81"
FUNN_3 = "01JF3K7Q2M8V4X6Z9B1C3D5E82"


def _med_db(url: str, db: str) -> str:
    d = urlsplit(url)
    return urlunsplit((d.scheme, d.netloc, f"/{db}", d.query, d.fragment))


@pytest.fixture(scope="session")
def test_db_url():
    hoved = innstillinger()["tjenester"]["postgres_url"]
    navn = f"juss_api_test_{uuid.uuid4().hex[:10]}"
    try:
        admin = psycopg.connect(hoved, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as e:
        pytest.skip(f"Postgres er ikke tilgjengelig: {e}")
    admin.execute(f'CREATE DATABASE "{navn}"')
    url = _med_db(hoved, navn)
    try:
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute((ROT / "ingest" / "skjema.sql").read_text(encoding="utf-8"))
        yield url
    finally:
        admin.execute(f'DROP DATABASE IF EXISTS "{navn}" WITH (FORCE)')
        admin.close()


def _seed(conn: psycopg.Connection, docx: Path) -> None:
    conn.execute("INSERT INTO lov (id, kort, tittel, url, hentet) VALUES (%s, 'buofl', 'Bustadoppføringslova', "
                 "'https://lovdata.no/lov/1997-06-13-43', now())", (BUOFL,))
    for lid, par, nr, tekst in [
        (LEDD_18_1, "18", 1, "Dersom overtakinga skjer for seint, kan forbrukaren krevje dagmulkt."),
        (LEDD_18_2, "18", 2, TEKST_18_2),
        (LEDD_18_3, "18", 3, "Dagmulkt kan krevjast for høgst 100 dagar, jf. § 12."),
        (LEDD_12_1, "12", 1, "Entreprenøren skal stille garanti."),
    ]:
        conn.execute("INSERT INTO ledd (id, lov_id, paragraf, ledd_nr, tekst, tekst_norm, url, paragraf_tittel) "
                     "VALUES (%s, %s, %s, %s, %s, lower(%s), %s, %s)",
                     (lid, BUOFL, par, nr, tekst, tekst, f"https://lovdata.no/lov/1997-06-13-43/§{par}",
                      "Dagmulkt" if par == "18" else "Garanti"))
    conn.execute("INSERT INTO begrep_ledd VALUES ('kj:Dagmulkt', %s, 'manuelt')", (LEDD_18_2,))
    conn.execute("INSERT INTO henvisning VALUES (%s, %s, 'paragraf', 'jf', 'regex', 0.95)",
                 (LEDD_18_3, f"{BUOFL}/§12"))
    conn.execute("INSERT INTO henvisning VALUES (%s, %s, 'ledd', 'henvisning', 'regex', 0.85)",
                 (LEDD_18_1, LEDD_18_2))

    conn.execute("INSERT INTO kontrakt VALUES (%s, 'k01.docx', 'abc123', 'buofl_oppforing')", (KONTRAKT_ID,))
    for nr, fra in [("4.2", 12), ("4.1", 10)]:
        conn.execute("INSERT INTO klausul VALUES (%s, %s, %s, 'Dagmulkt', 'Tekst', %s, %s, %s)",
                     (f"{KONTRAKT_ID}/{nr}", KONTRAKT_ID, nr, ["4 Frister", f"{nr} Dagmulkt"], fra, fra + 1))
    conn.execute("INSERT INTO kjoring (id, kontrakt_id, status, ferdig, kostnad_usd) "
                 "VALUES (%s, %s, 'ferdig', now(), 0.1234)", (KJORING_FERDIG, KONTRAKT_ID))
    conn.execute("INSERT INTO kjoring (id, kontrakt_id, status) VALUES (%s, NULL, 'parser')", (KJORING_PAAGAAR,))
    for fid, klausul, alv, status in [(FUNN_1, f"{KONTRAKT_ID}/4.2", "hoy", "verifisert"),
                                      (FUNN_2, None, "middels", "uverifisert"),
                                      (FUNN_3, f"{KONTRAKT_ID}/4.1", "lav", "verifisert")]:
        conn.execute("INSERT INTO funn (id, kjoring_id, klausul_id, type, begrep, vurdering, alvorlighet, "
                     "begrunnelse, forslag_tekst, avgjort_av, status) VALUES "
                     "(%s, %s, %s, %s, 'kj:Dagmulkt', 'STRIDER_MOT_LOV', %s, 'Fordi.', NULL, 'regel', %s)",
                     (fid, KJORING_FERDIG, klausul, "mangel" if klausul is None else "strid", alv, status))
    conn.execute("INSERT INTO sitat VALUES (%s, %s, '1 promille av det samla vederlaget', true, 'verifisert')",
                 (FUNN_1, LEDD_18_2))
    conn.execute("INSERT INTO steg_resultat (kjoring_id, steg, nokkel, payload) VALUES "
                 "(%s, 'skriv_docx', 'kjoring', %s)", (KJORING_FERDIG, psycopg.types.json.Jsonb(str(docx))))


@pytest.fixture
def db_url(test_db_url, tmp_path):
    """Ferske data per test: tabellene tømmes og fylles på nytt (bare i testdatabasen)."""
    docx = tmp_path / "ut.docx"
    docx.write_bytes(b"PK\x03\x04 falsk docx")
    with psycopg.connect(test_db_url, autocommit=True) as conn:
        conn.execute("TRUNCATE lov, ledd, henvisning, konstant, begrep_ledd, kontrakt, klausul, kjoring, funn, "
                     "sitat, steg_resultat, eval_rapport CASCADE")
        _seed(conn, docx)
    return test_db_url


class _IngenSok:
    async def sok(self, tekst, lover, k):
        return []


def _ingen_verifier(ledd):
    raise AssertionError("testen må gi sin egen verifier_fabrikk")


@pytest.fixture
def arbeidsflyt():
    return FalskArbeidsflyt()


@pytest.fixture
def lag_klient(db_url, arbeidsflyt, tmp_path):
    """lag_klient(**overstyr) gir en TestClient med testdatabasen og falsk Temporal."""
    klienter = []

    def lag(**overstyr):
        # Ingen ekte OpenSearch eller Jev i testene, med mindre testen gir sin egen.
        overstyr.setdefault("sokemotor", _IngenSok())
        overstyr.setdefault("verifier_fabrikk", _ingen_verifier)
        db = Database(db_url, max_size=2)
        avh = Avhengigheter(db=db, arbeidsflyt=arbeidsflyt, leddkilde=PostgresLeddkilde(db),
                            filmappe=tmp_path / "filer", **overstyr)
        k =TestClient(lag_app(avh))
        k.__enter__()
        klienter.append(k)
        return k

    yield lag
    for k in klienter:
        k.__exit__(None, None, None)


@pytest.fixture
def klient(lag_klient):
    return lag_klient()


@pytest.fixture
def sql(db_url):
    """Les eller skriv direkte i testdatabasen."""
    with psycopg.connect(db_url, autocommit=True, row_factory=psycopg.rows.dict_row) as conn:
        def kjor(q, *p):
            cur = conn.execute(q, p)
            return cur.fetchall() if cur.description else None

        yield kjor


def valider(komponent: str | None, data, liste: bool = False, skjema: dict | None = None):
    """Valider et svar mot contracts/api.openapi.yaml (komponent eller et vilkårlig skjema)."""
    uri = "urn:kontrakt:openapi"
    reg = Registry().with_resource(uri, DRAFT202012.create_resource(KONTRAKT))
    if skjema is None:
        skjema = {"$ref": f"{uri}#/components/schemas/{komponent}"}
        if liste:
            skjema = {"type": "array", "items": skjema}
    Draft202012Validator(skjema, registry=reg).validate(data)


def valider_problem(svar, status: int):
    assert svar.status_code == status, svar.text
    assert svar.headers["content-type"].startswith("application/problem+json")
    assert svar.headers["schema-versjon"]
    valider(None, svar.json(), skjema=KONTRAKT["components"]["responses"]["Feil"]["content"]
            ["application/problem+json"]["schema"])
    assert svar.json()["status"] == status
