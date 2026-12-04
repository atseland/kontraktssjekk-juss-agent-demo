"""G10 ingest → Postgres, OpenSearch, Neo4j. Type B.

Krav til implementasjonen:
  - ingest.lag_ledd_id(lov_id: str, paragraf: str, ledd: int) -> str gir ID-ene i
    contracts/lagring.yaml id_eksempler.
  - ingest/skjema.sql har CREATE TABLE for alle tabellene i lagring.yaml, med minst
    kolonnene derfra og primærnøklene i lagring.yaml primaernokler.
"""
import re

import pytest

from _hjelp import attr_eller_xfail, fil_eller_xfail, les_yaml, modul_eller_xfail

LAGRING = les_yaml("lagring.yaml")


@pytest.mark.parametrize("eks", LAGRING["id_eksempler"], ids=lambda e: e["ledd_id"])
def test_lag_ledd_id(eks):
    lag = attr_eller_xfail(modul_eller_xfail("ingest"), "lag_ledd_id")
    assert lag(eks["lov_id"], eks["paragraf"], eks["ledd"]) == eks["ledd_id"]


def _del_paa_toppnivaa(tekst: str, skille: str = ",") -> list[str]:
    deler, dybde, start = [], 0, 0
    for i, c in enumerate(tekst):
        if c == "(":
            dybde += 1
        elif c == ")":
            dybde -= 1
        elif c == skille and dybde == 0:
            deler.append(tekst[start:i])
            start = i + 1
    deler.append(tekst[start:])
    return [d.strip() for d in deler if d.strip()]


def _tabeller(sql: str) -> dict[str, dict]:
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)
    ut = {}
    for m in re.finditer(r"create\s+table\s+(?:if\s+not\s+exists\s+)?([\w.\"]+)\s*\(", sql, re.I):
        dybde, i = 1, m.end()
        while dybde and i < len(sql):
            dybde += {"(": 1, ")": -1}.get(sql[i], 0)
            i += 1
        kropp = sql[m.end():i - 1]
        kolonner, pk = set(), []
        for d in _del_paa_toppnivaa(kropp):
            ord_ = d.split()
            forste = ord_[0].strip('"').lower()
            if forste == "primary":
                pk = [k.strip().strip('"').lower() for k in re.search(r"\((.*?)\)", d).group(1).split(",")]
            elif forste in {"constraint"} and "primary key" in d.lower():
                pk = [k.strip().strip('"').lower() for k in re.search(r"primary\s+key\s*\((.*?)\)", d, re.I).group(1).split(",")]
            elif forste not in {"foreign", "unique", "check", "constraint", "exclude", "like"}:
                kolonner.add(forste)
                if re.search(r"\bprimary\s+key\b", d, re.I):
                    pk = [forste]
        ut[m.group(1).strip('"').split(".")[-1].lower()] = {"kolonner": kolonner, "pk": pk}
    return ut


def test_parseren_takler_vanlig_sql():
    t = _tabeller("""
        CREATE TABLE konstant (id text PRIMARY KEY, verdi numeric(10, 2), enhet text, ledd_id text);
        create table if not exists steg_resultat (
            kjoring_id text, steg text, nokkel text, payload jsonb, opprettet timestamptz default now(),
            primary key (kjoring_id, steg, nokkel)
        );""")
    assert t["konstant"] == {"kolonner": {"id", "verdi", "enhet", "ledd_id"}, "pk": ["id"]}
    assert t["steg_resultat"]["pk"] == ["kjoring_id", "steg", "nokkel"]


@pytest.mark.parametrize("tabell", sorted(LAGRING["postgres"]))
def test_skjema_sql_har_tabellen(tabell):
    faktisk = _tabeller(fil_eller_xfail("ingest/skjema.sql").read_text(encoding="utf-8"))
    assert tabell in faktisk, f"skjema.sql mangler tabellen {tabell}"
    mangler = set(LAGRING["postgres"][tabell]) - faktisk[tabell]["kolonner"]
    assert not mangler, f"{tabell} mangler kolonnene {mangler}"
    if tabell in LAGRING["primaernokler"]:
        assert faktisk[tabell]["pk"] == LAGRING["primaernokler"][tabell], f"{tabell}: feil primærnøkkel"
