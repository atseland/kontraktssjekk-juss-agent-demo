# review/

Temporal-arbeidsflyten som setter sammen domenemodulene: én `GjennomgangWorkflow` per kontrakt (workflow-ID = `kjoring_id`). Kontrakt: `contracts/temporal.yaml`, docs/kontrakter.md §3. Port G4.

```sh
uv run python -m review.worker                         # worker med de ekte modulene
uv run python -m review.kjor <fil> [--med-worker]      # start én kjøring uten api/, skriv ut funnene
uv run pytest tests/review                             # hele workflowen med fakes i Temporal sitt testmiljø
```

| Fil | Ansvar |
|---|---|
| `arbeidsflyt.py` | Workflowen: ruting, parallellitet, budsjettvakt, query `status`, signal `advokat_vurdering` |
| `aktiviteter.py` | De 12 aktivitetene (`AKTIVITETER`), idempotens mot `steg_resultat` |
| `valg.py` | `AKTIVITETSVALG` (tidsavbrudd, forsøk, nivå) og `idempotensnokkel` |
| `modeller.py` | `GjennomgangInput` og `Steg`: det som går gjennom Temporal |
| `lager.py` | `PgLager` (Postgres) og `MinneLager` (tester); `PgSvarcache` = modellcache i `modell_cache` |
| `avhengigheter.py` | Domenemodulene aktivitetene bruker; settes av worker, kjor eller test |
| `worker.py`, `kjor.py` | Prosessene |
| `typer.py` | Typene fra `schema/` (midlertidig avvik, se under) |
| `historikk/*.json` | Eksporterte workflow-historikker. G4 spiller dem av. |

## Slik virker det

- **Bare ID-er i Temporal.** Hver aktivitet får `Steg` (kjoring_id, klausul_id, begrep, Kjoring-tilstand, små parametere), leser det den trenger fra `steg_resultat` og gir tilbake et lite sammendrag med `kostnad_usd`. Fullt resultat lagres i `steg_resultat.payload.data`.
- **Idempotens:** finnes `(kjoring_id, steg, nokkel)` allerede, returneres det lagrede svaret uten nytt kall. Funn skrives i samme transaksjon som steget (de gamle funnene for klausulen slettes først), så et nytt forsøk gir ikke dobbelt funn.
- **Kjoring i Postgres:** hver aktivitet skriver workflowens Kjoring-tilstand til `kjoring` før den gjør jobben. Sluttilstanden skrives av `skriv_docx`, som også kalles (uten docx) når kjøringen feiler. `kjoring` har tilleggskolonnene `klausuler`, `ferdige` og `docx_ref`.
- **Filer:** `fil_ref` er en sti på disk, relativ til roten av repoet (`.data/filer/<kjoring_id>/<filnavn>`). `.docx` med kommentarer havner ved siden av (`…-kommentert.docx`), og stien står i `kjoring.docx_ref`.
- **Kostnad:** klientene som koster penger (Jev, Claude), lages på nytt for hvert aktivitetskall med en felles cache i `modell_cache`, så kostnaden per kall er eksakt også ved parallelle klausuler. Cachetreff koster 0. Retrieval-kostnad (embedding, rerank) telles ikke ennå.

## Flyt per klausul

Høyst 4 klausuler om gangen. Innledningen (`0`) og rene overskrifter (under 40 tegn egen tekst) analyseres ikke.

0. Én gang per kjøring, etter `parse_kontrakt`: `hent_kontraktsfakta` (vederlag, rett til grunn, omfang), kildekontrollert i `verify/`. Feiler steget, går gjennomgangen som før. `sjekk_regler` fyller tomme `vederlag_kr` og `omfatter_rett_til_grunn` fra den; klausulen selv vinner. `omfang = utenfor` gir et varsel fra `fullstendighet` (`kj:Virkeomrade`, `KAN_IKKE_AVGJORES`, uverifisert). Se docs/kontraktsendringer/004.
1. `klassifiser` → de 3 sikreste begrepene (p ≥ 0,5). Ingen begreper: ferdig, ingen funn.
2. `finn_kandidater` → `velg_ledd`.
3. Per begrep: `hent_fakta`, og `sjekk_regler` hvis begrepet har en Fakta-klasse (`kj:Frist` og `kj:Ufravikelighet` har ikke).
4. Ruting, én samlet vurdering per klausul:
   - lovbrudd (R-…) → `STRIDER_MOT_LOV`, avgjort av `regel`, uten `vurder` (regel 1)
   - ingen valgte ledd og ingen playbookbrudd → ingen funn
   - ellers `vurder`: `godta` brukes (regel 2), ellers `eskaler` (regel 3)
   - playbookbrudd (P-…) uten lovstrid → `AVVIK_PLAYBOOK`, avgjort av `regel`
5. `SAMSVAR` gir ikke funn. Ellers `skriv_funn` og `verifiser_sitater` (regel 4).
6. Et funn er `verifisert` bare når det har sitater og alle er verifisert. Ellers `uverifisert` (regel 5).

Til slutt `fullstendighet`: påkrevde begreper (ontologien, `pakrevd_i`) som ingen klausul ble klassifisert med, sjekkes med `regulerer`. Regulerer kontrakten dem ikke, blir det funn med `type = mangel`, `klausul_id = null`, vurdering `STRIDER_MOT_LOV` (som eksempelet i docs §8) og status `uverifisert`. Deretter `skriv_docx`.

Har kjøringen uverifiserte funn, blir den `venter_vurdering` (docx er da skrevet) og venter på `advokat_vurdering` for hvert av dem, høyst 30 dager. Deretter `ferdig`; funnstatusene skrives til Postgres.

## Budsjettvakt

`budsjett.maks_usd_per_kjoring` (config) leses av `parse_kontrakt` og ligger i historikken. Før `eskaler` og `skriv_funn` sjekker workflowen at brukt + reservert for kall som pågår + anslag (0,03) + reserve (0,03) holder seg under grensen. Når den ikke gjør det:
- klausulen eskaleres ikke og får funn med vurdering `KAN_IKKE_AVGJORES`, fast begrunnelse, ingen sitater og status `uverifisert`
- funn som er avgjort men ikke fikk skrevet begrunnelse, beholder vurderingen og får fast begrunnelse
- `Kjoring.feil` sier hvor mange klausuler dette gjaldt.

## Avvik og valg (agentens, ikke eierens)

- **schema og pg:** `review` har ikke `schema` eller `pg` i `kan_kalle`. `typer.py` henter typene med `importlib`, og `lager.py` bruker psycopg. Forslag: [docs/kontraktsendringer/003](../docs/kontraktsendringer/003-review-avhengigheter.md).
- **Ett funn per klausul:** `skriv_funn` og `verifiser_sitater` har nøkkel per klausul i kontrakten, så en klausul med flere begreper får én samlet vurdering, med begrepet til første regelbrudd (eller det sikreste begrepet).
- **`vurder` med `avsta`** eskaleres som `eskaler`.
- **`usikker` fra `eskaler` brukes ikke:** vurderingen fra Opus gjelder, også når den sier `usikker`. Funnet blir likevel `uverifisert` hvis sitatene ikke holder.
- **`kontrakt_id` = `kjoring_id`:** `parse_kontrakt` gir kontrakten og klausul-ID-ene samme ULID som kjøringen, så `Kjoring` er gyldig fra første tilstand og én kontrakt hører til én kjøring.
- **Signalet og `funn.status`:** `advokat_vurdering` skrives til Postgres først når alle uverifiserte funn er vurdert (siste `skriv_docx`). En kjøring uten uverifiserte funn er lukket med en gang. `api/` må derfor skrive `funn.status` selv og tåle at workflowen er avsluttet.
- **Retriever:** `review.worker.lag_retriever` bruker `retrieval.lag_ekte_retriever()`.
- Langfuse-sporing og Opper-økt per kjøring er ikke bygget.
