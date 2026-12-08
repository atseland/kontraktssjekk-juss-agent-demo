# 006: `GET /kjoringer` lister kjøringene

**GODKJENT MED ENDRING 2026-12-08** av Codex på vegne av eieren. Eieren delegerte godkjenningen til Codex. Endringer fra Codex, lagt inn: (1) OpenAPI-beskrivelsen sier «Sortert etter lagret `startet` synkende, deretter `id` synkende ved likt tidspunkt», og api/ bruker `ORDER BY startet DESC, id DESC`. (2) web lytter bare på 127.0.0.1 (`--hostname 127.0.0.1` i `dev` og `start`), fordi listen gjør kjørings-ID-ene, som gir tilgang til kontrakt, funn og Word-fil, synlige for alle som når tjenesten.

Forslag fra agenten som bygde `web/`.

**Endring:** `tests/porter-forslag/contracts/api.openapi.yaml` får operasjonen `list_kjoringer`: `GET /kjoringer?grense=20`, som gir `Kjoring[]`, nyeste først. Ingen nye skjemaer; `Kjoring` brukes som den er, så LinkML trenger ingen endring.

**Hvorfor:** Forsiden i `web/` viser «Nylig åpnet». Uten et liste-endepunkt kan den bare vise kjøringer som er startet eller åpnet i samme nettleser (`localStorage`). Kjøringer som er startet fra `review.kjor`, en annen nettleser eller assistenten, finnes ikke på forsiden, og eieren må lime inn en lenke for å se dem. Filnavnet hentes med `GET /kjoringer/{id}/kontrakt` per rad, som i dag.

**Forbrukere som påvirkes:**
- `api/` må implementere ruten (G1 feiler til den finnes). Det er en enkel `SELECT … ORDER BY startet DESC LIMIT`.
- `web/` må kjøre `pnpm generer` for nytt stempel, og kan så bytte `localStorage`-listen mot endepunktet.
- `assistant/` (ikke bygget): kan få et lesende verktøy senere; ingen endring i `assistent.yaml` nå.

**Brytende:** nei, bare en ny operasjon.
