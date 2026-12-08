# 005: `web/src/kontrakt/api.ts` meldes implementert

Forslag fra agenten som bygde `web/`. Venter på eieren.

**Endring:** `tests/porter-forslag/tests/porter/implementert.yaml` legger til `web/src/kontrakt/api.ts`.

**Hvorfor:** Fila finnes og er generert fra `contracts/api.openapi.yaml` med stempel (`web/scripts/generer-kontrakt.mjs`, `pnpm generer`). G1 består allerede. Når den står i `implementert.yaml`, blir en manglende eller utdatert fil en vanlig feil i stedet for xfail.

**Forbrukere som påvirkes:** bare `web/`.

**Brytende:** nei.

**Rekkefølge med 006:** Godkjennes 006 samtidig, må `pnpm generer` kjøres i `web/` etterpå, ellers feiler G1 på stempelet.
