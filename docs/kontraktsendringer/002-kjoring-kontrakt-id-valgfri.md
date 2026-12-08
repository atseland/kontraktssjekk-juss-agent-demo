# 002: `Kjoring.kontrakt_id` er valgfri til kontrakten er lest inn

Forslag fra agenten som bygde `api/`. **AVVIST 2026-12-08** av Codex på vegne av eieren (eieren delegerte godkjenningen 2026-12-08). Grunn: kontrakten får allerede kjøringens ID (`review.med_kontrakt_id`), så api/ svarer med kjøringens ID før parsing. Ingen kontraktsendring trengs.

**Endring:**
- `tests/porter-forslag/contracts/api.openapi.yaml`: `Kjoring.kontrakt_id` tas ut av `required` og blir `{type: [string, "null"]}`.
- `tests/porter-forslag/contracts/schema.linkml.yaml`: `Kjoring.kontrakt_id` mister `required: true`.

Begge må endres sammen, fordi porten sjekker at påkrevde felt er like i LinkML og OpenAPI. `make schema` må kjøres etterpå (nye stempler i `schema/`).

**Hvorfor:** `POST /kontrakter` lager kjøringen før `parse_kontrakt` har laget kontrakten. Tabellen `kjoring` har derfor `kontrakt_id` uten NOT NULL ("kjøringen finnes før kontrakten er parset", `ingest/skjema.sql`). Kontrakten krever likevel en `kontrakt_id` (og LinkML en ULID) i `Kjoring`, så `GET /kjoringer/{id}` rett etter opplasting kan ikke svare riktig. Det samme gjelder query `status` i `review/` før parsing.

**Slik gjør `api/` det nå, uten endringen:** svarer `kontrakt_id: ""` til `review/` har skrevet ID-en i `kjoring.kontrakt_id`. Det består OpenAPI (`type: string`), men ikke LinkML-mønsteret `Ulid`. Alternativet var å lage en ULID ved opplasting og skrive den i `kjoring`. Det ble forkastet, fordi `kjoring` da kan peke på en kontrakt som aldri blir laget hvis `review/` velger sin egen ID.

**Forbrukere som påvirkes:** `web/` og `assistant/` (genererte typer: `kontrakt_id` blir `string | null`), `review/` (query `status` kan gi null før parsing), `eval/` (ingen bruk funnet).

**Brytende:** ja for klienter som antar at feltet alltid er en streng. Ingen av dem finnes ennå.
