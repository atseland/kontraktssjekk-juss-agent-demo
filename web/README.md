# web/

Arbeidsflaten for advokaten: last opp kontrakt, les funnene ved siden av klausulen, avgjør, last ned Word-fila.
Next.js (App Router) med React, Tailwind, TanStack Query og Motion. Alt er klientkomponenter; siden snakker
bare med `api/` (docs/moduler.yaml).

```sh
make app            # fra rota: API, worker og web sammen → http://localhost:3000
pnpm dev            # bare web (API-et må kjøre på :8000)
pnpm generer        # lag src/kontrakt/api.ts på nytt fra contracts/api.openapi.yaml
```

| Fil | Ansvar |
|---|---|
| `src/kontrakt/api.ts` | Generert fra kontrakten (port G1). Rediger aldri for hånd. |
| `src/lib/api.ts` | Typet klient mot `/api/*`, som `next.config.ts` sender videre til API-et. |
| `src/lib/juss.ts` | Navn på begreper og lover, lovhenvisninger i vanlig form, gruppering av funn. |
| `src/lib/historikk.ts` | «Nylig åpnet» i nettleseren, fordi API-et ikke har en liste over kjøringer. |
| `src/komponenter/` | Forside, arbeidsflate (dokument, funnliste, funndetalj, lovgrunnlag, forslag, vurdering). |

API-adressen kan overstyres med `KONTRAKTSSJEKK_API_URL`.
