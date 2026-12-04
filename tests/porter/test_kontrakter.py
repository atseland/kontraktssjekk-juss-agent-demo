"""Kontraktene selv: gyldige, og enige med hverandre. Kjører alltid."""
import re

import pytest
import yaml
from jsonschema import Draft202012Validator
from linkml_runtime.utils.schemaview import SchemaView
from openapi_spec_validator import validate as valider_openapi

from _hjelp import IMPLEMENTERT_FIL, KONTRAKTER, ROT, les_json, les_yaml, openapi_validator, protokoller

SV = SchemaView(str(KONTRAKTER / "schema.linkml.yaml"))
KLASSER = set(SV.all_classes())
MODULER = yaml.safe_load((ROT / "docs" / "moduler.yaml").read_text(encoding="utf-8"))["moduler"]
OPENAPI = les_yaml("api.openapi.yaml")
EKSEMPLER = les_yaml("eksempler.yaml")
TEMPORAL = les_yaml("temporal.yaml")
LAGRING = les_yaml("lagring.yaml")


def _paakrevde(klasse: str) -> set:
    return {s.name for s in SV.class_induced_slots(klasse) if s.required or s.identifier}


def _slots(klasse: str) -> set:
    return {s.name for s in SV.class_induced_slots(klasse)}


def _type_moenster(navn: str) -> str:
    return SV.get_type(navn).pattern


# --- LinkML ---

def test_linkml_har_kjernetypene():
    for k in ["Ledd", "Klausul", "Kontrakt", "Kandidat", "Beslutning", "Sitat", "Verifisering",
              "Funn", "FunnUtkast", "Eskalering", "Regelbrudd", "Kjoring", "Playbookregel", "EvalRapport"]:
        assert k in KLASSER, f"{k} mangler i schema.linkml.yaml"


def test_linkml_referanser_finnes():
    kjente = KLASSER | set(SV.all_enums()) | set(SV.all_types())
    for klasse in KLASSER:
        for slot in SV.class_induced_slots(klasse):
            assert slot.range in kjente, f"{klasse}.{slot.name} har ukjent range {slot.range}"


@pytest.mark.parametrize("eksempel", LAGRING["id_eksempler"], ids=lambda e: e["ledd_id"])
def test_ledd_id_moenster_godtar_eksemplene(eksempel):
    assert re.fullmatch(_type_moenster("LeddId"), eksempel["ledd_id"])


def test_ulid_moenster():
    ulid = _type_moenster("Ulid")
    assert re.fullmatch(ulid, "01JF3K7Q2M8V4X6Z9B1C3D5E7G")
    assert re.fullmatch(ulid, "7ZZZZZZZZZZZZZZZZZZZZZZZZZ"), "største ULID"
    assert not re.fullmatch(ulid, "8ZZZZZZZZZZZZZZZZZZZZZZZZZ"), "over 128 bit"
    assert not re.fullmatch(ulid, "01JF3K7Q2M8V4X6Z9B1C3D5E7"), "25 tegn"
    assert not re.fullmatch(ulid, "01JF3K7Q2M8V4X6Z9B1C3D5E7I"), "I er ikke Crockford base32"
    assert re.fullmatch(_type_moenster("KlausulId"), "01JF3K7Q2M8V4X6Z9B1C3D5E7G/4.2")


# --- OpenAPI ---

def test_openapi_er_gyldig():
    valider_openapi(OPENAPI)


@pytest.mark.parametrize("navn", sorted(n for n in OPENAPI["components"]["schemas"] if n not in {"LeddId"}))
def test_openapi_skjema_speiler_linkml(navn):
    assert navn in KLASSER, f"OpenAPI-skjemaet {navn} har ingen klasse i schema.linkml.yaml"
    skjema = OPENAPI["components"]["schemas"][navn]
    paakrevd = set(skjema.get("required", []))
    assert paakrevd <= _slots(navn), f"{navn}: ukjente felt {paakrevd - _slots(navn)}"
    mangler = _paakrevde(navn) - paakrevd
    assert not mangler, f"{navn}: påkrevd eller identifikator i LinkML, men ikke påkrevd i OpenAPI: {mangler}"


def _alle_skjemaer(node, sti="$"):
    if isinstance(node, dict):
        yield sti, node
        for k, v in node.items():
            yield from _alle_skjemaer(v, f"{sti}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _alle_skjemaer(v, f"{sti}[{i}]")


def test_openapi_har_ingen_utypede_objekter():
    """{type: object} uten properties lar hva som helst gå gjennom, f.eks. sitater: [{}]."""
    for sti, s in _alle_skjemaer(OPENAPI["components"]["schemas"]):
        if s.get("type") == "object":
            assert "properties" in s or "additionalProperties" in s, f"utypet objekt i {sti}"


@pytest.mark.parametrize("klasse", sorted(EKSEMPLER))
def test_eksempler_mot_openapi(klasse):
    v = openapi_validator(OPENAPI, klasse)
    for eks in EKSEMPLER[klasse]["gyldig"]:
        feil = next(v.iter_errors(eks), None)
        assert feil is None, f"gyldig {klasse} avvist: {feil.message}"
    for eks in EKSEMPLER[klasse]["ugyldig"]:
        assert not v.is_valid(eks), f"ugyldig {klasse} godtatt: {eks}"


@pytest.mark.parametrize("klasse", sorted(EKSEMPLER))
def test_eksempler_bruker_linkml_slots(klasse):
    for eks in EKSEMPLER[klasse]["gyldig"]:
        assert set(eks) <= _slots(klasse), f"{klasse}: ukjente felt {set(eks) - _slots(klasse)}"
        assert _paakrevde(klasse) <= set(eks), f"{klasse}: gyldig eksempel mangler {_paakrevde(klasse) - set(eks)}"


# --- JSON Schema ---

@pytest.mark.parametrize("fil", ["samtale.schema.json", "decide.schema.json"])
def test_json_schema_er_gyldig(fil):
    Draft202012Validator.check_schema(les_json(fil))


def test_samtale_eksempler_validerer():
    skjema = les_json("samtale.schema.json")
    v = Draft202012Validator(skjema)
    for eks in skjema["examples"]:
        feil = list(v.iter_errors(eks))
        assert not feil, f"{eks}: {feil[0].message}"


def test_decide_testtilfeller_validerer():
    skjema = les_json("decide.schema.json")
    svar = Draft202012Validator({**skjema["$defs"]["svar"], "$defs": skjema["$defs"]})
    besl = SV.get_enum("Beslutningstype").permissible_values
    typer = set()
    for t in skjema["x-testtilfeller"]:
        typer.add(t["type"])
        assert t["type"] in besl, t["navn"]
        assert not list(svar.iter_errors(t["svar"])), t["navn"]
        assert t["forventet"]["utfall"] in SV.get_enum("Utfall").permissible_values
    assert any(len(t["svar"]["answers"]) > 1 for t in skjema["x-testtilfeller"]), "mangler tilfelle med flere svar"


def test_decide_avviser_ugyldige_sannsynligheter():
    skjema = les_json("decide.schema.json")
    svar = Draft202012Validator({**skjema["$defs"]["svar"], "$defs": skjema["$defs"]})
    daarlig = {"answers": [{"type": "choice", "choice": "SAMSVAR", "confidence": 0.9,
                            "probabilities": [{"value": {}, "probability": 2}]}]}
    assert not svar.is_valid(daarlig)


# --- Assistent ---

def test_assistentverktoy_peker_paa_api():
    a = les_yaml("assistent.yaml")
    assert a["pi"]["noTools"] is True
    navn = [v["navn"] for v in a["verktoy"]]
    assert len(navn) == len(set(navn))
    for v in a["verktoy"]:
        metode, sti = v["operasjon"].split(" ", 1)
        assert sti in OPENAPI["paths"] and metode.lower() in OPENAPI["paths"][sti], v
        op = OPENAPI["paths"][sti][metode.lower()]
        endrer = metode != "GET" and not op.get("x-lesende", False)
        assert v["endrer"] == endrer, f"{v['navn']}: endrer må være {endrer}"
    m, s = a["henvisning"]["verifiseres_med"].split(" ", 1)
    assert m.lower() in OPENAPI["paths"][s]
    assert re.search(a["henvisning"]["format"], "[[ledd:LOV-1992-07-03-93/§4-19/1]]")


def test_ingen_sti_parameter_kan_inneholde_skraastrek():
    """Ledd-ID-er har skråstreker og må gå i query, ikke i stien."""
    for sti, ops in OPENAPI["paths"].items():
        for op in ops.values():
            for p in op.get("parameters", []):
                if "$ref" in p:
                    p = OPENAPI["components"]["parameters"][p["$ref"].rsplit("/", 1)[1]]
                if p["in"] == "path":
                    ref = p["schema"].get("$ref", "")
                    assert not ref.endswith("/LeddId"), f"{sti}: {p['name']} er en LeddId i stien"


# --- Temporal ---

def _type(uttrykk: str) -> str:
    return uttrykk.removesuffix("?").removesuffix("[]")


def test_temporal_aktiviteter_er_konsistente():
    primitive = {"str", "bool", "Fakta"}  # Fakta genereres fra ontology/
    review_kan = set(MODULER["review"]["kan_kalle"])
    navn = [a["navn"] for a in TEMPORAL["aktiviteter"]]
    assert len(navn) == len(set(navn))
    for a in TEMPORAL["aktiviteter"]:
        assert a["modul"] in review_kan, f"{a['navn']}: review kan ikke kalle {a['modul']}"
        for typ in [*a["inn"], a["ut"]]:
            assert _type(typ) in KLASSER | primitive, f"{a['navn']}: ukjent type {typ}"
        assert a["tidsavbrudd_s"] > 0 and a["forsok"] >= 1
        assert a["nokkel"] in {"kjoring", "klausul", "klausul_begrep"}, a["navn"]
    wf = TEMPORAL["workflow"]
    assert wf["queries"]["status"] in KLASSER and wf["ut"] in KLASSER
    for typ in [*wf["inn"].values(), *(t for s in wf["signals"].values() for t in s.values())]:
        assert _type(typ) in primitive


def test_aktiviteter_per_begrep_har_begrepsnokkel():
    """Kjører en aktivitet én gang per begrep, må begrepet med i idempotensnøkkelen."""
    for a in TEMPORAL["aktiviteter"]:
        per_begrep = a["navn"] in {"hent_fakta", "sjekk_regler"}
        assert (a["nokkel"] == "klausul_begrep") == per_begrep, a["navn"]


def test_idempotensnokkel_er_unik_i_eksemplene():
    idem = TEMPORAL["idempotens"]
    assert idem["nokkel"] == LAGRING["primaernokler"]["steg_resultat"]
    sett = [(e["steg"], e["nokkel"]) for e in idem["eksempler"]]
    assert len(sett) == len(set(sett))


def test_signal_kommentar_er_valgfri_som_i_rest():
    rest = OPENAPI["components"]["schemas"]["Funnvurdering"]
    signal = TEMPORAL["workflow"]["signals"]["advokat_vurdering"]
    assert "kommentar" not in rest["required"] and signal["kommentar"].endswith("?")


# --- Protokoller ---

def test_protokollene_er_runtime_checkable_og_eid_av_kjente_moduler():
    p = protokoller()
    for navn, modul in p.EIERE.items():
        proto = getattr(p, navn)
        assert getattr(proto, "_is_runtime_protocol", False), f"{navn} er ikke @runtime_checkable"
        assert MODULER.get(modul, {}).get("type") == "kode", f"{navn}: {modul} er ikke en kodemodul"
    for navn in p.FABRIKKER:
        assert MODULER.get(navn.split(".")[0], {}).get("type") == "kode", navn


# --- Lagring ---

def test_lagring_dekker_ledd():
    ledd_slots = _slots("Ledd") - {"begreper"}
    assert ledd_slots - {"lov_kort"} <= set(LAGRING["postgres"]["ledd"]), "ledd-tabellen mangler felt fra Ledd"
    assert LAGRING["opensearch"]["felter"]["id"] == "keyword"
    assert LAGRING["opensearch"]["vektor_dimensjon"] == 1024
    for tabell, kolonner in LAGRING["primaernokler"].items():
        assert set(kolonner) <= set(LAGRING["postgres"][tabell]), tabell


# --- implementert.yaml ---

def test_implementert_har_bare_kjente_noekler():
    data = yaml.safe_load(IMPLEMENTERT_FIL.read_text(encoding="utf-8")) or {}
    kode = {m for m, d in MODULER.items() if d.get("type") == "kode"}
    for n in data.get("leveranser") or []:
        assert n in kode or "/" in n, f"ukjent leveranse {n}"
