# Kontraktssjekk

**AI-gjennomgang av byggekontrakter der ingen lovhenvisning slipper gjennom uten å være kontrollert.** Språkmodeller skriver overbevisende juss med paragrafer som ikke sier det de påstår. Her må hvert sitat stå ordrett i loven, tall sjekkes av faste regler, og det som ikke kan bekreftes, legges frem for advokaten i stedet for å vises som sikkert.

![Flyten: last opp en kontrakt, se funnene komme mens analysen går, godkjenn funnene som venter på deg, og last ned Word-fila](docs/bilder/flyt.gif)

**Prøv demoen: [kontraktssjekk.vercel.app](https://kontraktssjekk.vercel.app)** (innspilte kjøringer av ekte gjennomganger, ingen opplasting og ingen data sendes).

Demo og PoC, bygget for bustadoppføringslova (buofl). Last opp en kontrakt (Word eller PDF). Etter 2–4 minutter får du:
- klausuler som strider mot ufravikelig lov eller avviker fra byråets playbook, og klausuler som mangler
- for hvert funn: alvorlighetsgrad, begrunnelse, ordrett lovsitat med lenke til Lovdata og forslag til ny tekst
- et varsel når kontrakten trolig ikke er omfattet av buofl
- kontrakten som .docx med kommentarer, etter at advokaten har godkjent eller avvist funnene

## Hvordan det henger sammen

Modellene vurderer og skriver. Koden eier reglene, kildene og formatet.

```mermaid
flowchart LR
    K[Kontrakt<br/>Word/PDF] --> P[Parse<br/>klausuler]
    P --> KL[Klassifiser<br/>Jev]
    KL --> S[Finn lovledd<br/>graf + hybridsøk + rerank]
    S --> R[Sjekk regler<br/>fakta → regler i kode]
    R -->|brudd| F
    R -->|ikke avgjort| V{Vurder<br/>Jev}
    V -->|sikker| F
    V -->|usikker| E[Eskaler<br/>stor LLM]
    E --> F[Skriv funn<br/>LLM]
    F --> KK[Kildekontroll<br/>ordrett sitat + Jev]
    KK -->|verifisert| UT[Funn + .docx]
    KK -->|uverifisert| A[Advokaten<br/>godkjenner/avviser]
    A --> UT
```

Hele løpet er en Temporal-arbeidsflyt per kontrakt, så en kjøring tåler omstart og kan vente på advokaten i dager. Grensene mellom modulene er maskinlesbare kontrakter (`contracts/`) med porttester som agentene som bygde systemet ikke kunne endre (se [Porttester og lås](#porttester-og-lås)). Fullt modulkart: [`docs/modulkart.html`](docs/modulkart.html).

## Resultater

Målt på to sett med syntetiske kontrakter og plantede feil. Løypa er justert mot utviklingssettet, men ikke mot eval-settet, så eval-tallene er de ærlige.

| | Utviklingssettet | Eval-settet, blind | Eval-settet, etter parserretting |
|---|---|---|---|
| Plantede lovbrudd som ble flagget | 12 av 12 | 25 av 28\* | 18 av 28 |
| … med riktig lovledd | 12 av 12 | 13 av 28 | 14 av 28 |
| … med riktig lovledd og verifisert sitat | 11 av 12 | 10 av 28 | 12 av 28 |
| Lokker (lovlige klausuler) holdt rene | 3 av 4 | 4 av 10 | 9 av 10 |
| Grensetilfeller med funn | | 4 av 4 | 3 av 4 |
| Kontrakt utenfor buofl fikk varsel | ja | ja | ja |
| Tid per kontrakt | 2–4 min | ikke logget | ikke logget |

\*Oppblåst: i fire av åtte kontrakter delte parseren ikke opp vanlige punktnumre («9.9 tekst»), så hele kapitler ble én klausul, og ett funn telte som treff på alle punktene i kapitlet. Det var evalen som avslørte feilen. Etter rettingen ble de fire kontraktene kjørt på nytt; den runden er ikke blind, men rettingen er generell og ikke tilpasset fasiten.

Hva tallene sier: på kontrakter løypa ikke er tilpasset, finner den omtrent halvparten av lovbruddene med riktig lovledd, og når den treffer, er sitatet nesten alltid verifisert. Den flagger sjelden lovlige klausuler, men er for forsiktig: flere klare brudd endte som «kan ikke avgjøres» eller som avvik fra playbook. Usikkerheten er stor: 28 poster og én kjøring per kontrakt gir omtrent ±10 prosentpoeng, og fasiten er ikke kontrollert av en jurist. En tidligere måling på utviklingssettet med Claude via Opper (eldre kode) ga 10 av 12 flagget og 7 av 12 verifisert.

<details>
<summary>Flere skjermbilder</summary>

![Et funn med kildekontroll, lovgrunnlag og forslag til ny tekst](docs/bilder/demo.gif)

![Forsiden med opplasting og siste gjennomganger](docs/bilder/forside.png)
![Et funn med kildekontroll og lovgrunnlag](docs/bilder/funn.png)
![Forslag til ny tekst, vist som endringer](docs/bilder/forslag.png)

</details>

## Hvorfor så mange deler

| Del | Hvorfor den trengs |
|---|---|
| Ontologi (LinkML) | Én liste over hva som kan avgjøres. Typer, regler og prompts genereres fra den, så de ikke kan gli fra hverandre. |
| Graf (Neo4j) | Lovledd henviser til hverandre. Grafen finner leddet som unntaket står i, ikke bare det som ligner på teksten. |
| Hybridsøk og reranker | Juridisk språk treffes dårlig av ren vektorsøk; BM25 fanger faste uttrykk, embeddings fanger omskrivinger. |
| Jev (beslutningsmodell) | Små, kalibrerte valg (hvilket begrep, hvilke ledd, er dette i samsvar) med sikkerhet, så bare usikre saker koster en stor modell. |
| Regler i kode (`verify/regler.py`) | Tall og frister («minst 2 G», «0,75 promille per dag») avgjøres av kode, ikke av en modell. |
| Temporal | Kjøringer som tåler feil og omstart, og som kan vente på advokatens vurdering. |

## Arbeidsdeling

| Komponent | Rolle | Teknologi |
|---|---|---|
| Ontologi | Hva som kan avgjøres: begreper, felter, alternativer | LinkML, SKOS |
| Kunnskapsgraf | Hvor det står: lov → paragraf → ledd, henvisninger | Neo4j (n10s) |
| Søk | Hybridsøk på leddnivå | OpenSearch (BM25 og kNN), embeddings `bge-m3` |
| Reranker | Snevrer kandidatene inn til topp 30 | `bge-reranker-v2-m3` |
| Beslutningsmodell | Avgjør: klassifisering, utvalg av kilder, samsvar, kildekontroll, eskalering | Jev `typesafe/jev-1.14.0` |
| LLM i løypa | Skriver og resonnerer: begrunnelser, ny tekst, eskalerte saker | Claude Haiku, Sonnet, Opus 5.5 |
| Assistent (planlagt) | Skal snakke med brukeren: forklarer funn, slår opp i loven, starter gjennomganger | GPT 6.2 Sol (medium) i pi-agent |

## Flyt per klausul

1. **Klassifiser:** Jev velger ontologibegrep.
2. **Finn kandidater:** Begrepsoppslag i grafen og hybridsøk gir kandidatledd. Grafen utvides ett steg langs henvisninger, og en reranker snevrer inn til topp 30.
3. **Velg kilder:** Jev velger relevante ledd, eller «ingen gjelder».
4. **Sjekk regler:** Haiku henter ut tall og fakta, og reglene i `verify/regler.py` sjekker dem. Faktaene brukes bare når sitatet de bygger på, står ordrett i klausulen.
5. **Vurder:** Jev avgjør samsvar eller avvik. Er den usikker, eskaleres saken til Opus med extended thinking.
6. **Skriv og kontroller:** Sonnet skriver begrunnelse og ny tekst. Kildekontrollen krever ordrett sitat *og* at Jev bekrefter at leddet støtter påstanden.
7. **Fullstendighet og utdata:** Påkrevde begreper som mangler i kontrakten, blir funn. Til slutt lages .docx.

## Assistenten (planlagt)

Ikke bygget ennå: `assistant/` er tom, og `make app` starter bare API, worker og web. Under står planen.

Brukeren skal snakke med en assistent i `assistant/`. Det er en Node-tjeneste som bygger på pi-agent (`@earendil-works/pi-coding-agent`, SDK-modus).

- Assistenten gjør ikke gjennomgangen selv. Den bruker verktøy mot `api/` for å starte kjøringer, hente funn, slå opp og søke i lovtekst, og godkjenne eller avvise funn.
- Lovhenvisninger i svarene skrives som `[[ledd:ID]]`. De kontrolleres av `verify/` før de vises.
- Pi sine innebygde kodeverktøy (`read`, `bash`, `edit`, `write`) er slått av.

**Lokal utvikling:** `openai-codex/gpt-6.2-sol` med thinking `medium`, via Codex-abonnementet. Assistenten bruker OAuth-tokenene fra Codex-profilen på maskinen (`~/.codex/auth.json`), så det trengs ingen egen innlogging i pi.

**Ved publisering:** Det velges en annen modell og en annen innlogging. Det er bare konfigurasjon (`assistent` i `config/settings.json`).

## Modelltilgang

Jev, embeddings og rerank hentes fra **Opper** med én API-nøkkel. LLM-rollene (fakta, skriv, eskaler) går også via Opper til Claude, eller lokalt via `codex exec` når `llm.leverandor` i `config/settings.json` er `codex`. Det er standard i dette repoet, og tallene i GPT-kolonnen over er målt slik.

## Demo-modus

Med `NEXT_PUBLIC_DEMO=1` kjører `web/` uten backend. Den spiller av tre ekte kjøringer fra `web/src/demo/data/`, som `uv run scripts/eksporter-demo` henter fra en lokal installasjon. Vurderingene lagres bare i nettleseren. Det er dette som kjører på Vercel.

## Lokalt oppsett

```sh
uv sync                      # Python 3.12 og avhengighetene (.venv)
docker compose up -d         # Postgres, OpenSearch, Neo4j, Temporal (OrbStack)
docker compose --profile langfuse up -d   # Langfuse, ved behov
make schema                  # generer typene i schema/ fra contracts/ og ontology/
make test-porter
```

- **Innstillinger:** `config/settings.json` (i git). Overstyr lokalt i `config/settings.local.json` eller med miljøvariabler `JUSS_<SEKSJON>__<NØKKEL>` (se `.env.example`).
- **Opper-nøkkelen** står aldri i en fil. Den leses fra `OPPER_API_KEY`, ellers fra macOS-nøkkelringen (tjeneste `opper`). `scripts/opper-nokkel` skriver den ut for skall-bruk.
- **Terskler** for beslutningene står i `decision/terskler.yaml`. De er midlertidige til `eval/` har satt dem.
- **Kilder og testkontrakter:** `uv run scripts/hent-kilder` laster ned lovteksten (Lovdatas åpne data) og kildedokumentene i [kilder/kilder.yaml](kilder/kilder.yaml) til `kilder/`, som ikke er i git. [samples/contracts/](samples/contracts/README.md) er et utviklingssett med syntetiske kontrakter og en åpen fasit, generert med `scripts/generer-kontrakter`.
- beslutninger: `/v3/compat/decisions`
- reranking: `/v3/rerank`
- embeddings: `/v3/compat/embeddings`
- Claude: `/v3/compat/v1/messages`

Modell-ID-er står i konfigurasjon, så både beslutningsmodeller og LLM-er kan byttes og sammenlignes uten kodeendring. Detaljer og budsjettregler: [`docs/kontrakter.md` §10](docs/kontrakter.md).

## Moduler

| Mappe | Ansvar |
|---|---|
| `web/` | Next.js: opplasting, funn ved siden av klausulen, godkjenning, Word-fil |
| `assistant/` | pi-agent (Node/TS): samtale med brukeren, verktøy mot `api/` (ikke bygget) |
| `api/` | FastAPI: starter arbeidsflyt, leverer funn og .docx |
| `review/` | Temporal-arbeidsflyt per kontrakt, eskalering, kø for manuell vurdering |
| `parse/` | Docling: kontrakt → klausuler |
| `retrieval/` | Hybridsøk, grafutvidelse og reranking |
| `decision/` | Beslutninger via Opper Decisions API, og terskler |
| `llm/` | Claude-kall og prompts |
| `verify/` | Kildekontroll og lovregler i kode |
| `output/` | .docx med kommentarer |
| `ontology/` | LinkML og SKOS: eneste kilde til begreper |
| `schema/` | Generert fra ontologien: Pydantic, TS-typer, SHACL |
| `playbook/` | Byråets standpunkter (YAML) |
| `ingest/` | Offline: Lovdata → Postgres, OpenSearch og Neo4j |
| `eval/` | Syntetiske kontrakter og fasit, kalibrering, måling |

## Regler

- Ontologien er eneste kilde til begreper, og alt genereres inn i `schema/`.
- Jev får bare rå tekst (klausuler og lovledd), aldri LLM-sammendrag.
- Domenemoduler kjenner ikke hverandre. Bare `review/` setter dem sammen.
- Hvert sitat peker på en `ledd_id`. Funn uten verifisert kilde vises aldri som sikre.
- Eksterne kall går gjennom grensesnitt (`SearchBackend`, `GraphStore`, `DecisionBackend`, `LLMClient`, `DocumentParser`, `OutputWriter`) og spores i Langfuse.

## Porttester og lås

Kontraktene mellom modulene står maskinlesbart i [`contracts/`](contracts/README.md): LinkML for typene, OpenAPI for REST, JSON Schema for WebSocket og Jev, YAML for Temporal, lagring og assistentverktøy, og Python-protokoller for domenemodulene. `docs/kontrakter.md` forklarer dem. Er de uenige, gjelder `contracts/`.

Grensene i modulkartet er gatet av porttester i `tests/porter/` (oversikt i `docs/moduler.yaml`). Kjør dem med `make test-porter`. De kjører også i git-hookene før commit, merge og push.

- `test_kontrakter.py` sjekker at kontraktene er gyldige og enige med hverandre.
- `test_g0`–`test_g10` sjekker hver grense. Så lenge en modul ikke finnes, markeres testen som forventet feil (xfail, «ikke implementert»). Når modulen kommer, blir testen en vanlig test som må bestå.

Porttestene og `contracts/` er **låst**, og bare eieren kan endre dem:
1. **`tests/porter/LAAS`** inneholder sha256 for hver låst fil. En hash av LAAS ligger utenfor repoet, i `~/.config/juss-demo/porter-laas.sha256`, sammen med en kopi av sist godkjente innhold (`godkjent/`).
2. **`chflags schg`** gjør at filene ikke kan endres, flyttes eller slettes uten sudo.
3. **Claude Code** har deny-regler og sandkasse for Bash i `.claude/settings.json`.

Kommandoer for eieren (ligger i det låste skriptet, ikke i Makefile, som agenter kan endre):
- `scripts/godkjenn-porter` viser alt som er endret siden sist godkjenning, også forslagene, ber om godkjenning, skriver LAAS og låser. Godkjenningen gjelder nøyaktig innholdet som ble vist; feiler noe, rulles alt tilbake.
- `scripts/godkjenn-porter --laas-opp` låser opp for redigering for hånd.
- `scripts/godkjenn-porter --laas-paa` slår på agentsperrer og git-hooks, og godkjenner og låser.
- `scripts/godkjenn-porter --laas-av` slår av hele låsen (oppsettfase).

Når en modul er ferdig, føres den inn i `tests/porter/implementert.yaml` (via forslag). Etter det er manglende eksporter og filer vanlige feil i portene, ikke xfail.

Agenter følger reglene i [AGENTS.md](AGENTS.md). Forslag til endringer legges i `tests/porter-forslag/` og `docs/kontraktsendringer/`.

## Avgrensning

**Med:** Bustadoppføringslova, avhendingslova, forbrukerkjøpsloven, avtaleloven § 36 og finansavtaleloven, fra Lovdata sitt åpne API. En playbook på cirka 8 regler.

**Kjente svakheter:** Kildekontrollen sjekker påstandene modellen leverer med lovsitat. Den frie begrunnelsen som vises til advokaten, sjekkes ikke setning for setning, så en frist eller paragraf som bare står der, er ikke kontrollert. Eskaleringer som svarer «i samsvar», men er merket usikre, gir ikke funn. Kontrollen av om avtalen omfatter rett til grunn sjekker at sitatet står i kontrakten, ikke at det sier ja eller nei. Arbeidsflyten venter på advokaten i 30 dager.

**Ikke med (veien videre):** rettspraksis, forarbeider, NS-standarder, datavern, pålogging og M365-integrasjon.

## Evaluering

Eval-settet er 8 syntetiske kontrakter med 28 plantede lovbrudd, 10 lokker (lovlige klausuler som ligner brudd), 4 grensetilfeller og én kontrakt utenfor buofl. Oppskriften er skrevet av eieren. Kontraktene ble generert utenfor repoet, så agentene som bygger løypa ikke ser dem: Gemma 4 31B skrev, og Claude Haiku og DeepSeek kontrollerte hver kontrakt blindt og sendte tilbake det som var galt (uplanlagte brudd, lokker som faktisk var ulovlige), i opptil fem runder. Svakheter begge kontrollørene var enige om og som ble stående, er ført i fasiten som «uplanlagt» og teller verken som treff eller falsk alarm. Genereringen kostet under 2 dollar.

Ikke målt ennå: feilaktige henvisninger per 100 funn (krever at hvert ekstra funn vurderes for hånd), og sammenligning med én stor LLM som gjør alt. Eval-settet er delvis brukt opp, fordi parserfeilen ble rettet etter å ha sett resultatet. Neste ærlige måling trenger et nytt skjult sett.

## Plan

1. Docker Compose, og lovene hentet fra Lovdata inn i Postgres
2. Søkeindeks, graf og henvisninger
3. Ontologi og kobling mellom begreper og ledd
4. Søkeløype, testkontrakter og fasit
5. Jev-beslutninger og kalibrering av terskler
6. LLM-steg, kildekontroll og Word-utdata
7. UI, eval-skjermbilde og README

## Lisens og kilder

Koden er lisensiert under [MIT](LICENSE).

Lovteksten kommer fra Lovdatas åpne datasett og er brukt under [Norsk lisens for offentlige data (NLOD) 2.0](https://data.norge.no/nlod/no/2.0): «Inneholder data under Norsk lisens for offentlige data (NLOD) tilgjengeliggjort av Lovdata.» Lovteksten ligger ikke i git; `scripts/hent-kilder` laster den ned.

Testkontraktene i `samples/contracts/` er syntetiske og laget for dette prosjektet. Firmaer, personer og adresser i dem er oppdiktet. Kildene de er laget fra, med lisens, står i [kilder/kilder.yaml](kilder/kilder.yaml). Playbook-reglene er eksempler laget for demoen, ikke et byrås standpunkter.
