# api/

REST-API-et (FastAPI) mot `web/` og `assistant/`. Kontrakt: `contracts/api.openapi.yaml` (port G1), forklart i `docs/kontrakter.md` §2, §3 og §9.

```sh
docker compose up -d                       # Postgres, OpenSearch, Temporal
uv run uvicorn api:app --port 8000         # http://localhost:8000/docs
uv run pytest tests/api                    # egen testdatabase, falsk Temporal
```

Innstillingene leses fra `config/` (`tjenester.postgres_url`, `temporal_*`, `opensearch_url`). Ingen tilkoblinger åpnes ved import.

## Filer

| Fil | Ansvar |
|---|---|
| `app.py` | Rutene og `Avhengigheter` (Postgres, Temporal, søk, verifier, filmappe), som tester bytter ut |
| `modeller.py` | Svar- og forespørselstyper med samme navn og påkrevde felt som kontrakten |
| `feil.py` | `application/problem+json` (RFC 9457) og headeren `Schema-Versjon` |
| `arbeidsflyt.py` | `Arbeidsflyt`: start `GjennomgangWorkflow`, query `status`, signal `advokat_vurdering`. `FalskArbeidsflyt` for tester |
| `lagring.py` | SQL for kjøringer, funn, kontrakter, docx-referanse og eval |
| `ledd.py` | `Leddkilde`: ledd med nabo-ledd og henvisninger fra Postgres |
| `sok.py` | `Sokemotor`: **midlertidig** BM25 mot OpenSearch, til `retrieval/` er klar |

## Oppførsel som ikke står i kontrakten

Valgene under er forslag fra agenten som bygde modulen, ikke eierens beslutninger.

- **Opplasting:** fila lagres i `.data/filer/<kjoring_id>/<filnavn>` (bare filnavnet, ikke stien). Bare `.docx` og `.pdf`, maks 25 MB. `fil_ref` til workflowen er den absolutte stien. Starter ikke workflowen, settes kjøringen til `feilet` og svaret er 503.
- **Workflow:** startes med navnet som streng (api importerer ikke `review/`), input `{kjoring_id, fil_ref, schema_versjon}`, workflow-ID = `kjoring_id`, task queue `tjenester.temporal_koe`. Signalet sendes med tre posisjonelle argumenter `(funn_id, status, kommentar)` som i §3.
- **`GET /kjoringer/{id}`:** status fra Postgres. Fremdrift fra query `status` (2 s tidsavbrudd) mens kjøringen pågår, ellers antall klausuler fra Postgres. `kontrakt_id` er `""` til kontrakten er lest inn (se `docs/kontraktsendringer/002-…`).
- **`GET /kjoringer/{id}/funn`:** `status` og `alvorlighet` kan ha flere verdier med komma. Sortert etter alvorlighet. `sitater` har ikke `verifisering` og `regelbrudd` utelates, fordi tabellene ikke har dem.
- **`GET /kjoringer/{id}/kontrakt`:** 409 før kontrakten er lest inn.
- **`PATCH /funn/{id}`:** oppdaterer Postgres og sender signalet i samme transaksjon. Er workflowen avsluttet, lagres vurderingen likevel. Er Temporal nede, rulles endringen tilbake (503). Kommentaren lagres ikke (ingen kolonne), den går bare med signalet.
- **`GET /kjoringer/{id}/docx`:** 409 hvis status ikke er `ferdig`. Fila finnes via `steg_resultat` (`skriv_docx`, nøkkel `kjoring`): payload som JSON-streng, eller objekt med `docx_ref`, `ref`, `sti` eller `resultat`.
- **`GET /ledd`:** tilleggsfelt `paragraf_tittel`, `nabo_ledd` (andre ledd i paragrafen) og `henvisninger` (`retning` `ut` eller `inn`; henvisninger til hele paragrafen tas med).
- **`POST /verifiser`:** bruker `verify.lag_drifts_verifier` (Jev via `verify/`, fordi api ikke kan kalle `decision/`). Uten `sitat` brukes hele leddet som sitat, så bare Jev avgjør om leddet støtter påstanden.
- **`POST /sok`:** `k` er 10 som standard, 1–50. Kildene er bare `bm25`.
- **Versjon:** alle svar har `Schema-Versjon: 1.0.0`. Sender klienten headeren `Schema-Versjon` med en annen hovedversjon, svarer API-et 400.
- **Feil:** alle feil, også valideringsfeil (422), er `application/problem+json`.
