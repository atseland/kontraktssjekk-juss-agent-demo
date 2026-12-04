"""G2 web ↔ assistant over WebSocket /ws/samtale. Typer B og E (invarianter).

Krav til implementasjonen:
  - web/src/kontrakt/samtale.ts er generert fra contracts/samtale.schema.json (stempel).
  - assistant/test/opptak/*.jsonl er innspilte samtaler, én fil per samtale og én melding
    per linje. Ingen fil er tom. Til sammen dekker de:
      * minst ett svar med henvisninger (melding_ferdig med ikke-tom henvisninger)
      * minst ett endrende verktøy som blir godkjent, og ett som blir avslått
  - Hver melding validerer mot samtale.schema.json, og:
      * hver [[ledd:ID]] i melding_ferdig.tekst står i henvisninger, og omvendt
      * et verktøy med endrer: true starter bare etter be_om_bekreftelse og bekreft{svar: true}
        for akkurat det kallet, og hver godkjenning brukes bare én gang
      * et avslått kall starter aldri
"""
import re

from jsonschema import Draft202012Validator

from _hjelp import KONTRAKTER, fil_eller_xfail, les_json, les_yaml, opptak_jsonl, sjekk_stempel

SKJEMA = Draft202012Validator(les_json("samtale.schema.json"))
ASSISTENT = les_yaml("assistent.yaml")
HENVISNING = re.compile(ASSISTENT["henvisning"]["format"])
ENDRER = {v["navn"] for v in ASSISTENT["verktoy"] if v["endrer"]}
OPPTAK = "assistant/test/opptak"


def test_web_typer_er_generert_fra_kontrakten():
    sjekk_stempel(fil_eller_xfail("web/src/kontrakt/samtale.ts"), KONTRAKTER / "samtale.schema.json")


def test_opptak_validerer_mot_skjemaet():
    for fil, meldinger in opptak_jsonl(OPPTAK):
        for i, m in enumerate(meldinger, 1):
            feil = next(SKJEMA.iter_errors(m), None)
            assert feil is None, f"{fil.name}:{i}: {feil.message}"


def test_henvisninger_stemmer_med_teksten():
    sett_henvisning = False
    for fil, meldinger in opptak_jsonl(OPPTAK):
        for i, m in enumerate(meldinger, 1):
            if m.get("type") != "melding_ferdig":
                continue
            i_tekst = {t[0] if isinstance(t, tuple) else t for t in HENVISNING.findall(m["tekst"])}
            oppgitt = {h["ledd_id"] for h in m["henvisninger"]}
            assert i_tekst == oppgitt, f"{fil.name}:{i}: tekst {i_tekst} ≠ henvisninger {oppgitt}"
            sett_henvisning |= bool(oppgitt)
    assert sett_henvisning, "ingen opptak har et svar med henvisninger"


def test_endrende_verktoy_krever_bekreftelse():
    godkjent_sett = avslatt_sett = False
    for fil, meldinger in opptak_jsonl(OPPTAK):
        bedt, godkjent, avslatt, brukt = {}, set(), set(), set()
        for i, m in enumerate(meldinger, 1):
            t, sted = m.get("type"), f"{fil.name}:{i}"
            if t == "be_om_bekreftelse":
                assert m["verktoy_kall_id"] not in bedt, f"{sted}: spurt to ganger om samme kall"
                bedt[m["verktoy_kall_id"]] = m["navn"]
            elif t == "bekreft":
                kid = m["verktoy_kall_id"]
                assert kid in bedt, f"{sted}: bekreft uten forespørsel"
                assert kid not in godkjent | avslatt, f"{sted}: kallet er allerede besvart"
                (godkjent if m["svar"] else avslatt).add(kid)
            elif t == "verktoy_start" and m["navn"] in ENDRER:
                kid = m["id"]
                assert kid not in avslatt, f"{sted}: {m['navn']} startet etter avslag"
                assert kid in godkjent and bedt[kid] == m["navn"], (
                    f"{sted}: {m['navn']} startet uten be_om_bekreftelse og bekreft{{svar: true}}"
                )
                assert kid not in brukt, f"{sted}: godkjenningen for {kid} er brukt før"
                brukt.add(kid)
        godkjent_sett |= bool(brukt)
        avslatt_sett |= bool(avslatt)
    assert godkjent_sett, "ingen opptak har et godkjent endrende verktøy"
    assert avslatt_sett, "ingen opptak har et avslått endrende verktøy"
