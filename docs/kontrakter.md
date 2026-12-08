# Kontrakter mellom modulene

Dette dokumentet beskriver hva som går over hver grense i [modulkartet](modulkart.html): typer, signaturer, ID-er og feilhåndtering.

**Fasit er de maskinlesbare kontraktene i [`contracts/`](../contracts/README.md)**, som porttestene sjekker mot. Dette dokumentet forklarer dem. Er de uenige, gjelder `contracts/`.

Typene er delt i to:
- **Strukturtyper** (Klausul, Ledd, Beslutning, Funn …) står i `contracts/schema.linkml.yaml` og er låst.
- **Domenebegreper og Fakta-klassene** per begrep står i `ontology/kontraktsjuss.linkml.yaml` (LinkML og SKOS) og kan endres uten eieren.

`make schema` genererer (med stempellinja `kontrakt-sha256: <hash av kilden>`):
- `schema/python/` (Pydantic v2)
- `schema/ts/` (TypeScript)
- `schema/jsonschema/`
- `schema/shacl/`

Typene under er skrevet i kompakt notasjon for å gjøre dem lesbare. Ved implementering skrives de som LinkML. Et eksempel finnes i §1.4.

Notasjon: `?` betyr valgfritt, `[]` betyr liste, `A | B` betyr enum eller union.

---

## 1. Felles typer (`schema/`)

### 1.1 ID-er

| ID | Format | Eksempel |
|---|---|---|
| `LovId` | Lovdata-ID | `LOV-1997-06-13-43` |
| `LeddId` | `{LovId}/§{paragraf}/{ledd}` | `LOV-1997-06-13-43/§18/2` |
| `BegrepId` | CURIE i ontologien | `kj:Dagmulkt` |
| `KontraktId` | ULID | `01JF3K…` |
| `KlausulId` | `{KontraktId}/{nummer}` | `01JF3K…/4.2` |
| `KjoringId`, `FunnId` | ULID | |
| `RegelId` | Lovregel `R-…`, playbook `P-…` | `R-DM-01`, `P-DM-01` |

ID-er er stabile og meningsbærende. En `LeddId` kan alltid slås opp i Postgres og lenkes til Lovdata.

### 1.2 Kilder og kontrakt

```ts
Ledd        { id: LeddId, lov_id: LovId, lov_kort: str, paragraf: str, ledd_nr: int,
              tekst: str, url: str, begreper: BegrepId[] }
Begrep      { id: BegrepId, pref_label: str, alt_labels: str[], bredere: BegrepId?,
              pakrevd_i: Kontraktstype[] }
Kontrakt    { id: KontraktId, filnavn: str, sha256: str, type: Kontraktstype, klausuler: Klausul[] }
Klausul     { id: KlausulId, nummer: str, overskrift: str?, tekst: str,
              sti: str[],                       // hierarki, f.eks. ["4 Frister", "4.2 Dagmulkt"]
              anker: { fra_avsnitt: int, til_avsnitt: int } }   // posisjon i .docx
Kontraktstype = "buofl_oppforing"
```

### 1.3 Søk, beslutning og funn

```ts
Kandidat    { ledd: Ledd, kilder: ("begrep"|"bm25"|"knn"|"graf")[], score: float,
              graf_sti: LeddId[]? }            // hvordan leddet ble nådd via henvisninger

Beslutning  { type: Beslutningstype, valgt: str | str[] | bool | null,
              sannsynligheter: { [alternativ: str]: float },
              konfidens: float, utfall: "godta" | "eskaler" | "avsta",
              terskel: float, modell: str, latens_ms: int }

Vurdering   = "SAMSVAR" | "STRIDER_MOT_LOV" | "AVVIK_PLAYBOOK" | "KAN_IKKE_AVGJORES"

Fakta       // generert per begrep fra ontologien, eksempel:
Dagmulkt    { sats: decimal?, enhet: "promille_per_dag" | "kr_per_dag" | null,
              minstebelop_kr: decimal?, tak_prosent: decimal?, utlosende_frist: str? }

Regelbrudd  { regel_id: RegelId, begrep: BegrepId, felt: str, verdi: any, krav: str, ledd_id: LeddId? }

Sitat       { ledd_id: LeddId, tekst: str, verifisering: Verifisering? }
Verifisering{ ordrett: bool, stotter: Beslutning, status: "verifisert" | "uverifisert" }

Funn        { id: FunnId, kjoring_id: KjoringId, klausul_id: KlausulId?,  // null ved mangel
              type: "strid" | "avvik" | "mangel", begrep: BegrepId,
              vurdering: Vurdering, alvorlighet: "hoy" | "middels" | "lav",
              begrunnelse: str, forslag_tekst: str?, sitater: Sitat[],
              regelbrudd: Regelbrudd[], avgjort_av: "regel" | "jev" | "opus",
              status: "verifisert" | "uverifisert" | "godkjent" | "avvist" }

Kjoring     { id: KjoringId, kontrakt_id: KontraktId,
              status: "mottatt" | "parser" | "analyserer" | "venter_vurdering" | "ferdig" | "feilet",
              fremdrift: { klausuler: int, ferdige: int }, startet: datetime, ferdig: datetime?,
              kostnad_usd: decimal, feil: str? }
```

### 1.4 Eksempel i LinkML

```yaml
classes:
  Funn:
    slots: [id, kjoring_id, klausul_id, type, begrep, vurdering, alvorlighet,
            begrunnelse, forslag_tekst, sitater, regelbrudd, avgjort_av, status]
    slot_usage:
      klausul_id: {required: false}
      sitater: {range: Sitat, multivalued: true, inlined_as_list: true}
      begrunnelse: {required: true}
  Dagmulkt:
    is_a: Fakta
    class_uri: kj:Dagmulkt
    annotations: {regulert_av: "LOV-1997-06-13-43/§18/2"}
    slots: [sats, enhet, minstebelop_kr, tak_prosent, utlosende_frist]
```

---

## 2. `web/` ↔ `api/`: REST

OpenAPI genereres fra FastAPI. Typene i `web/` genereres fra OpenAPI, så de kan ikke skrives for hånd. Feil returneres som `application/problem+json` (RFC 9457).

| Metode og sti | Inn | Ut |
|---|---|---|
| `POST /kontrakter` | multipart `fil` (.docx/.pdf) | `202 { kjoring_id }` |
| `GET /kjoringer/{id}` | | `Kjoring` |
| `GET /kjoringer/{id}/funn` | `?status=&alvorlighet=` | `Funn[]` |
| `GET /kjoringer/{id}/kontrakt` | | `Kontrakt` (klausuler, for visning side om side) |
| `PATCH /funn/{id}` | `{ status: "godkjent" \| "avvist", kommentar?: str }` | `Funn` |
| `GET /kjoringer/{id}/docx` | | `.docx` (409 hvis ikke ferdig) |
| `GET /ledd?ledd_id=…` | | `Ledd` med nabo-ledd og henvisninger. Ledd-ID-en har skråstreker og går derfor i query, ikke i stien. |
| `GET /eval/siste` | | `EvalRapport` (§8) |
| `POST /sok` | `{ tekst, lover?: LovId[], k?: int }` | `Kandidat[]` (for assistenten, §11) |
| `POST /verifiser` | `{ pastander: { tekst, ledd_id, sitat? }[] }` | `Verifisering[]` (for assistenten, §11) |

Fremdrift hentes ved polling av `GET /kjoringer/{id}` hvert sekund. Server-sent events kan komme senere.

---

## 3. `api/` ↔ `review/`: Temporal

```python
@workflow.defn
class GjennomgangWorkflow:
    @workflow.run
    async def run(self, inp: GjennomgangInput) -> Kjoring: ...
    @workflow.query
    def status(self) -> Kjoring: ...
    @workflow.signal
    async def advokat_vurdering(self, funn_id: FunnId, status: str, kommentar: str | None): ...

GjennomgangInput    { kjoring_id, fil_ref: str, schema_versjon: str }   # fil_ref = sti i objektlager eller disk
# Resultatet er Kjoring i sluttilstand. Funnene hentes med GET /kjoringer/{id}/funn.
```

- Workflow-ID = `kjoring_id`, så en kontrakt kan ikke startes to ganger.
- `api/` starter arbeidsflyten og leser status via query. `PATCH /funn` sender et signal.
- Arbeidsflyten lagrer bare ID-er. Store payloads ligger i Postgres (`steg_resultat`).

### Aktiviteter

Alle aktiviteter er idempotente med nøkkelen `(kjoring_id, steg, nokkel)`. Resultatet skrives til `steg_resultat` før det returneres. `nokkel` avhenger av nivået aktiviteten gjelder (`nokkel` i `contracts/temporal.yaml`), og lages av `review.idempotensnokkel`:

| Nivå | `nokkel` | Aktiviteter |
|---|---|---|
| `kjoring` | `"kjoring"` | `parse_kontrakt`, `hent_kontraktsfakta`, `fullstendighet`, `skriv_docx` |
| `klausul` | `"<klausul_id>"` | de fleste |
| `klausul_begrep` | `"<klausul_id>#<begrep_id>"` | `hent_fakta`, `sjekk_regler` (kjører én gang per begrep) |

| Aktivitet | Modul | Inn → ut | Tidsavbrudd / forsøk |
|---|---|---|---|
| `parse_kontrakt` | `parse/` | `fil_ref` → `Kontrakt` | 60 s / 3 |
| `hent_kontraktsfakta` | `llm/` | `Kontrakt` → `Kontraktsfakta` (kildekontrollert i `verify/`) | 120 s / 3 |
| `klassifiser` | `decision/` | `Klausul` → `Beslutning` (begreper) | 10 s / 5 |
| `finn_kandidater` | `retrieval/` | `Klausul, BegrepId[]` → `Kandidat[]` (rerangert, ≤ 30) | 20 s / 3 |
| `velg_ledd` | `decision/` | `Klausul, Kandidat[]` → `Beslutning` (LeddId[]) | 10 s / 5 |
| `hent_fakta` | `llm/` | `Klausul, BegrepId` → `Fakta` | 60 s / 3 |
| `sjekk_regler` | `verify/` | `Fakta, BegrepId` → `Regelbrudd[]` | 5 s / 3 |
| `vurder` | `decision/` | `Klausul, Ledd[], Playbookregel[]` → `Beslutning` (Vurdering) | 10 s / 5 |
| `eskaler` | `llm/` | `Klausul[], Ledd[], spørsmål` → `Eskalering` | 300 s / 2 |
| `skriv_funn` | `llm/` | `Klausul, Ledd[], Vurdering, Regelbrudd[]` → `FunnUtkast` | 120 s / 3 |
| `verifiser_sitater` | `verify/` | `FunnUtkast` → `Sitat[]` med `Verifisering` | 20 s / 3 |
| `fullstendighet` | `decision/` | `Kontrakt` → `Beslutning[]` per påkrevd begrep | 30 s / 3 |
| `skriv_docx` | `output/` | `Kontrakt, fil_ref, Funn[]` → `docx_ref` | 30 s / 3 |

### Rutingsregler i `review/`

1. Brudd på en lovregel fra `sjekk_regler` gir `STRIDER_MOT_LOV` med `avgjort_av = "regel"`. `vurder` hoppes over for det begrepet.
2. `vurder` med `utfall = "godta"` brukes direkte (`avgjort_av = "jev"`).
3. `utfall = "eskaler"`, eller når vurderingen avhenger av flere klausuler, går til `eskaler` (`avgjort_av = "opus"`).
4. `SAMSVAR` gir ikke noe funn. Alt annet går til `skriv_funn` og deretter `verifiser_sitater`.
5. Et funn med minst ett uverifisert sitat får `status = "uverifisert"`, og kjøringen går til `venter_vurdering`.

---

## 4. `review/` ↔ domenemodulene: grensesnitt (Python `Protocol`)

Domenemodulene importerer bare `schema/`, aldri hverandre. Unntaket er `verify/`, som bruker `DecisionClient` for støttesjekken.

```python
class DocumentParser(Protocol):
    def parse(self, fil: bytes, filnavn: str) -> Kontrakt: ...

class SearchBackend(Protocol):                      # retrieval/ – OpenSearch, senere Azure AI Search
    def sok(self, tekst: str, begreper: list[BegrepId], lover: list[LovId], k: int) -> list[Kandidat]: ...

class GraphStore(Protocol):                         # retrieval/ – Neo4j
    def ledd_for_begrep(self, begreper: list[BegrepId], lover: list[LovId]) -> list[LeddId]: ...
    def utvid(self, ledd: list[LeddId], kanter: list[str], dybde: int = 1) -> list[tuple[LeddId, list[LeddId]]]: ...
    def pakrevde_begreper(self, type: Kontraktstype) -> list[Begrep]: ...

class Reranker(Protocol):                           # retrieval/ – bge-reranker-v2-m3 via Opper /v3/rerank
    def rerank(self, sporring: str, kandidater: list[Kandidat], topp: int = 30) -> list[Kandidat]: ...

class Retriever(Protocol):                          # retrieval/ – begrep + søk + graf (60) → rerank (30)
    def finn_kandidater(self, klausul: Klausul, begreper: list[BegrepId], maks: int = 30) -> list[Kandidat]: ...

class DecisionClient(Protocol):                     # decision/ – Opper Decisions API (§5)
    def klassifiser(self, klausul: Klausul) -> Beslutning: ...
    def velg_ledd(self, klausul: Klausul, kandidater: list[Kandidat]) -> Beslutning: ...
    def vurder(self, klausul: Klausul, ledd: list[Ledd], regler: list[Playbookregel]) -> Beslutning: ...
    def stotter(self, ledd: Ledd, pastand: str) -> Beslutning: ...
    def regulerer(self, kontrakt: Kontrakt, begrep: Begrep) -> Beslutning: ...

class LLMClient(Protocol):                          # llm/
    def hent_fakta(self, klausul: Klausul, begrep: BegrepId) -> Fakta: ...              # Haiku
    def hent_kontraktsfakta(self, kontrakt: Kontrakt) -> Kontraktsfakta: ...          # Haiku, én gang per kjøring
    def skriv_funn(self, klausul: Klausul, ledd: list[Ledd], vurdering: Vurdering,
                   regelbrudd: list[Regelbrudd]) -> FunnUtkast: ...                     # Sonnet
    def eskaler(self, klausuler: list[Klausul], ledd: list[Ledd], sporsmal: str) -> Eskalering: ...  # Opus + thinking

class Verifier(Protocol):                           # verify/
    def sjekk_regler(self, fakta: Fakta, begrep: BegrepId) -> list[Regelbrudd]: ...
    def verifiser(self, sitat: Sitat, pastand: str) -> Verifisering: ...

class OutputWriter(Protocol):                       # output/
    def skriv(self, kontrakt: Kontrakt, kildefil: bytes, funn: list[Funn]) -> bytes: ...
```

```ts
FunnUtkast { begrunnelse: str, forslag_tekst: str?, alvorlighet, pastander: { tekst: str, sitat: Sitat }[] }
Eskalering { vurdering: Vurdering, begrunnelse: str, sitater: Sitat[], usikker: bool }
```

**Fabrikker** (`FABRIKKER` i `contracts/protocols.py`): de ekte implementasjonene settes sammen av deler som kan byttes med testdobler, så portene kan teste oppførsel uten nettverk:
- `retrieval.lag_retriever(sok, graf, rerank)`: gir aldri mer enn `maks` kandidater og beholder rekkefølgen fra reranker (G7).
- `llm.lag_klient(send)`: `send(sti, kropp)` er én HTTP-forespørsel til Opper; hver rolle bruker sin modell fra `llm.MODELLER` (G8).
- `verify.lag_verifier(beslutning, ledd)`: se kravene til `verify/` under (G11).

**Krav til `llm/`:**
- All utdata valideres mot Pydantic. Ugyldig utdata gir ett nytt forsøk med valideringsfeilen i prompten, og feiler deretter.
- Sitater må referere `ledd_id` fra leddene modellen fikk. Andre ID-er avvises.

**Krav til `verify/`** (port G11): `lag_verifier(beslutning, ledd)` setter sammen verifieren. `ordrett` betyr at sitatet finnes som delstreng i `ledd.tekst` etter normalisering (mellomrom, anførselstegn, bindestrek). `verifisert` krever både `ordrett` og at `stotter.valgt == true` med `utfall == "godta"`.

---

## 5. `decision/`: Python-modul mot Opper Decisions API

`decision/` er en vanlig Python-modul. Den implementerer `DecisionClient` (§4) og kaller Opper sitt OpenAI-kompatible beslutnings-endepunkt. Modulen kjenner terskler og modell. Domenet kjenner den bare gjennom typene i `schema/`.

```
POST https://api.opper.ai/v3/compat/decisions
{
  "model": "typesafe/jev-1.14.0",
  "input": "<rå tekst: klausul og lovledd, merket med ID-er>",
  "questions": [
    { "name": "LOV-1997-06-13-43/§18/2", "type": "predicate",
      "instructions": "Regulerer lovleddet [LOV-1997-06-13-43/§18/2] klausulen [4.2] direkte?" },
    …
  ]
}
→ 200
{ "answers": [ { "name": "LOV-1997-06-13-43/§18/2", "type": "predicate", "probability": 0.94 }, … ] }
```

Spørsmålstyper i Opper:
- `predicate` gir en sannsynlighet for ja.
- `choice` (2–255 alternativer) gir valg, sannsynligheter og konfidens.
- `score` gir en verdi på en ordnet skala.
- `locate` finner tekstspenn, men bare med Perplexity Decider v1.3.
- Et spørsmål modellen ikke vil svare på, kommer tilbake som `refusal`.

Kostnad og generasjons-ID kommer i svarheaderne.

| `Beslutningstype` | Opper-spørsmål | Alternativer | Avstår når |
|---|---|---|---|
| `KLASSIFISER_BEGREP` | `predicate` per begrep | begreper fra `schema/` | ingen over terskel |
| `VELG_LEDD` | `predicate` per kandidatledd (topp 30 etter reranking, ≤ 32 spørsmål per kall) | kandidatledd | ingen over terskel |
| `VURDER_SAMSVAR` | `choice` | 4 × `Vurdering` | `KAN_IKKE_AVGJORES` vinner |
| `STOTTER_PASTAND` | `predicate` | | `refusal` eller lav sannsynlighet |
| `REGULERER_BEGREP` | `predicate` | | `refusal` eller lav sannsynlighet |

**Mapping til `Beslutning` (§1.3):**
- For `predicate`: `valgt = p ≥ 0.5` og `konfidens = max(p, 1 − p)`.
- For `choice`: `valgt` og `konfidens` hentes direkte fra svaret, og `sannsynligheter` bygges fra listen `probabilities`.
- `refusal` gir `utfall = "avsta"`.

**Regler:**
- `input` er alltid rå kildetekst: klausul og lovledd. LLM-generert tekst er ikke tillatt, med unntak av påstanden i `STOTTER_PASTAND`, som er det som skal kontrolleres.
- Terskler leses fra `decision/terskler.yaml`, én per `Beslutningstype`. De settes av `eval/` og låses før testkjøring.
- `utfall` beregnes slik: `konfidens ≥ terskel` gir `godta`. Hvis avstå-alternativet vinner, eller svaret er `refusal`, blir det `avsta`. Ellers `eskaler`.
- Modellen er konfigurasjon (`modeller.beslutning` i `config/settings.json`, se §10). Samme kontrakt virker med `azure:eu/microsoft-decision-1`, `perplexity/pplx-decider-v1.3`, `gemini/gemini-decision-1` og andre. `eval/` kan derfor sammenligne beslutningsmodeller uten kodeendring.

**Valgfritt for kildekontrollen:** Med `perplexity/pplx-decider-v1.3` og et `locate`-spørsmål kan `verify/` finne det nøyaktige tekstspennet i leddet som støtter påstanden. Svaret gir posisjonene `start` og `end`, så sitatet blir ordrett per konstruksjon.

---

## 6. `ingest/` → lagrene

### Postgres

```sql
lov          (id text pk, kort text, tittel text, url text, hentet timestamptz)
ledd         (id text pk, lov_id fk, paragraf text, ledd_nr int, tekst text, tekst_norm text, url text)
henvisning   (fra text fk ledd, til text, til_type text, type text, kilde text, sikkerhet real)  -- kilde: regex|llm
konstant     (id text pk, verdi numeric, enhet text, ledd_id fk)        -- f.eks. LOV.buofl18.sats
begrep_ledd  (begrep_id text, ledd_id fk, kilde text)                    -- manuelt|foreslatt
kontrakt, klausul, kjoring, funn, sitat                                  -- speiler typene i §1
steg_resultat(kjoring_id, steg, nokkel, payload jsonb, opprettet, pk(kjoring_id, steg, nokkel))
```

### OpenSearch, indeks `ledd`

- `id`, `lov_kort`, `paragraf`, `begreper`: keyword
- `tekst`: text med norsk analyzer og synonymfilter generert fra SKOS (`alt_labels`, bokmål og nynorsk)
- `vektor`: knn_vector, 1024 dimensjoner (`BAAI/bge-m3` via Opper). Modellnavnet lagres i indeksens metadata.

### Neo4j

```cypher
(:Lov {id})-[:HAR]->(:Paragraf {id})-[:HAR]->(:Ledd {id})
(:Ledd)-[:HENVISER_TIL {type}]->(:Ledd|:Paragraf)
(:Ledd)-[:REGULERER]->(:Begrep {id})            // fra begrep_ledd
(:Begrep)-[:BREDERE]->(:Begrep)                 // skos:broader, importert med n10s
(:Playbookregel {id})-[:GJELDER]->(:Begrep)
```

Postgres er fasiten. OpenSearch og Neo4j kan alltid bygges på nytt fra Postgres og `ontology/` med `make reindex`.

---

## 7. `playbook/`: format

```yaml
- id: P-DM-01
  begrep: kj:Dagmulkt
  beskrivelse: "Dagmulkt skal ikke ha tak under 10 % av vederlaget"
  alvorlighet: middels
  betingelse: { felt: tak_prosent, operator: ">=", verdi: 10 }   # maskinell sjekk i verify/
  # eller: instruksjon: "…"                                        # fritekstregel, vurderes av Jev
  forankret_i: LOV-1997-06-13-43/§18/2                              # valgfri
```

Playbooken valideres mot et LinkML-skjema ved oppstart. En regel med ukjent `begrep` eller ukjent `felt` stopper oppstarten.

---

## 8. `eval/`

```yaml
# eval/fasit.yaml
- kontrakt: k03.docx
  forventet:
    - { klausul: "4.2", begrep: kj:Dagmulkt, vurdering: STRIDER_MOT_LOV, ledd: [LOV-1997-06-13-43/§18/2] }
    - { klausul: null,  begrep: kj:Garanti,  vurdering: STRIDER_MOT_LOV, type: mangel }
```

```ts
EvalRapport { kjort: datetime, kontrakter: int, plantede_feil: int, funnet: int, falske_alarmer: int,
              feil_henvisninger_per_100: float, eskaleringsandel: float,
              kostnad_per_kontrakt_usd: float, tid_per_kontrakt_s: float,
              per_steg: { [steg: str]: { presisjon: float, dekning: float } },
              terskler: { [type: str]: float }, baseline: EvalRapport? }   // én stor LLM gjør alt
```

`eval/` starter `GjennomgangWorkflow` direkte, ikke via REST. Den leser Langfuse-sporinger for kostnad og tid, og skriver rapporten til Postgres, der `GET /eval/siste` leser den.

---

## 9. Versjonering

- Skjemaversjonen (semver fra `contracts/schema.linkml.yaml`) følger med slik:
  - REST: svarheaderen `Schema-Versjon`.
  - Temporal: feltet `schema_versjon` i `GjennomgangInput`.
  - WebSocket: query-parameteren `?schema_versjon=` når forbindelsen åpnes. Selve meldingene har ikke feltet.
- Når et felt brytes eller fjernes, øker hovedversjonen, og `decision/` og `api/` avviser ukjente hovedversjoner med 400.
- Promptene i `llm/` er versjonert i Langfuse. Versjonen lagres sammen med hvert `Funn`.

---

## 10. Modelltilgang: alt via Opper

Alle modellkall går gjennom Opper med én API-nøkkel. Modell-ID-ene står i `modeller` i `config/settings.json`, ikke i koden. Nøkkelen leses fra `OPPER_API_KEY`, ellers fra macOS-nøkkelringen (tjeneste `opper`).

| Bruk | Opper-endepunkt | Modell (PoC) | Pris |
|---|---|---|---|
| Beslutninger | `/v3/compat/decisions` | `typesafe/jev-1.14.0` | $0.042 / M tok inn |
| Reranking | `/v3/rerank` | `berget/bge-reranker-v2-m3` | $0.108 / M tok |
| Embeddings | `/v3/compat/embeddings` | `deepinfra/BAAI/bge-m3` | ca. $0.01 / M tok |
| Uthenting av fakta | `/v3/compat/v1/messages` (Anthropic-kompatibel) | `anthropic/claude-haiku-5-5` | $0.1 / $0.5 per M |
| Begrunnelse og ny tekst | samme | `anthropic/claude-sonnet-5-5` | $2 / $10 per M |
| Eskalering | samme, med extended thinking | `anthropic/claude-opus-5-5` | $4 / $20 per M |

Prisene er fra katalogen i `modellvalg` per 2026-12-04.

- `llm/` bruker Anthropic-SDK-en med `base_url` satt til Opper. `retrieval/` og `decision/` bruker `httpx`.
- **Kostnad per kjøring:** Hver `Kjoring` og hver eval-kjøring får sin egen Opper-økt (`/v3/session/<sess_…>/…`). Kostnaden slås opp per økt og skrives til `Kjoring.kostnad_usd` og `EvalRapport`.
- **Budsjett:** Saldoen er liten, så det gjelder tre regler under utvikling:
  - Bruk Sonnet i stedet for Opus til eskalering.
  - Cache svar fra LLM og beslutninger på `(modell, prompt-hash)` i en egen cachetabell, ikke i `steg_resultat`.
  - Kjør hele eval-settet bare ved milepæler. Batch-varianter (`anthropic-batch/…`, halv pris) kan brukes i eval.
- **Senere:** EU-endepunkter finnes i samme katalog, for eksempel `azure:eu/microsoft-decision-1`, `vertexai/claude-sonnet-5-5-eu` og Berget (Sverige) for reranking. Bytte er bare konfigurasjon.


---

## 11. `assistant/`: samtaleagent (pi-agent)

Node/TypeScript-tjeneste som bygger inn pi-agent med SDK-en (`createAgentSession` fra `@earendil-works/pi-coding-agent`). Assistenten er brukerens grensesnitt til systemet. Den gjør ikke analysen selv, men bruker `api/` gjennom verktøy.

### Modell

| Miljø | Provider / modell | Thinking | Autentisering |
|---|---|---|---|
| Lokal utvikling | `openai-codex/gpt-6.2-sol` | `medium` | OAuth mot Codex-abonnementet, med tokenene fra Codex-profilen på maskinen (`~/.codex/auth.json`) |
| Publisert | bestemmes ved publisering | | |

Modellen leses fra `assistent` i `config/settings.json` (`provider`, `modell`, `thinking`, `auth`). Koden har ingen modell-ID-er.

### `web/` ↔ `assistant/`: WebSocket `/ws/samtale`

```ts
// klient → tjeneste
{ type: "melding", samtale_id: str, tekst: str, kjoring_id?: KjoringId }
{ type: "avbryt",  samtale_id: str }
{ type: "bekreft", samtale_id: str, verktoy_kall_id: str, svar: bool }   // for verktøy som endrer noe

// tjeneste → klient (oversatt fra pi-hendelser)
{ type: "tekst_delta",   tekst: str }                                    // message_update / text_delta
{ type: "verktoy_start", id, navn, argumenter }                          // tool_execution_start
{ type: "verktoy_slutt", id, navn, resultat_kort, feil?: str }           // tool_execution_end
{ type: "be_om_bekreftelse", verktoy_kall_id, beskrivelse }
{ type: "melding_ferdig", tekst: str, henvisninger: { ledd_id, status: "verifisert" | "uverifisert" }[] }
{ type: "ferdig" }                                                       // agent_settled
```

- `samtale_id` tilsvarer én pi-sesjon. Sesjonene lagres som JSONL i `assistant/.data/sessions/`. Eval bruker `SessionManager.inMemory()`.
- Er `kjoring_id` satt, legges kontrakten og funnene til i konteksten når samtalen starter, som et sammendrag fra `api/`.

### Verktøy (TypeBox-skjema, `assistant/tools/`)

| Verktøy | Kaller | Endrer noe? |
|---|---|---|
| `start_gjennomgang` | `POST /kontrakter` (fil lastet opp i UI-et, referert med ID) | ja, krever bekreftelse |
| `hent_status` | `GET /kjoringer/{id}` | nei |
| `list_funn` | `GET /kjoringer/{id}/funn` | nei |
| `vis_klausul` | `GET /kjoringer/{id}/kontrakt` | nei |
| `sla_opp_ledd` | `GET /ledd?ledd_id=…` | nei |
| `sok_i_loven` | `POST /sok` | nei |
| `vurder_funn` | `PATCH /funn/{id}` | ja, krever bekreftelse |
| `hent_docx` | `GET /kjoringer/{id}/docx`, returnerer en nedlastingslenke | nei |

- Typene i verktøyene genereres fra OpenAPI, på samme måte som i `web/`.
- Pi sine innebygde verktøy er slått av (`noTools`), og bare verktøyene over registreres som `customTools`. Pi har ikke eget tilgangssystem, så tilgangen styres av hvilke verktøy assistenten får.

### Regler for svar

1. Juridiske påstander skal ha en henvisning på formen `[[ledd:LOV-1997-06-13-43/§18/2]]`. Henvisningen må gjelde et ledd som et verktøy har returnert i samme samtale.
2. Når `message_end` kommer, sender tjenesten påstandene til `POST /verifiser`. Henvisninger som ikke kan bekreftes, merkes `uverifisert` i `melding_ferdig`, og `web/` viser dem som det.
3. Assistenten kan forklare og diskutere funn. Den kan ikke lage nye funn. Nye vurderinger går alltid gjennom løypa i `review/`.
4. Instruksjonene til assistenten ligger som en pi-skill i `assistant/skills/kontraktssjekk/SKILL.md` (rolle, verktøybruk, henvisningsformat og tone mot jurister).
