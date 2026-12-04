# Kontrakter (maskinlesbare)

Filene her er **fasit** for grensene i modulkartet. [docs/kontrakter.md](../docs/kontrakter.md) forklarer dem. Er de to uenige, gjelder disse filene.

Katalogen er låst sammen med porttestene. Endringer går via `tests/porter-forslag/contracts/…` og `scripts/godkjenn-porter`.

| Fil | Innhold | Port |
|---|---|---|
| `schema.linkml.yaml` | Felles typer (`Klausul`, `Ledd`, `Beslutning`, `Funn` …) | G9, brukes av alle |
| `api.openapi.yaml` | REST-API-et til `api/` | G1, G3 |
| `samtale.schema.json` | WebSocket-protokollen `web/` ↔ `assistant/` | G2 |
| `assistent.yaml` | Verktøyene til assistenten | G3 |
| `temporal.yaml` | Arbeidsflyt, aktiviteter, tidsavbrudd og nye forsøk | G4 |
| `protocols.py` | Python-grensesnittene til domenemodulene | G5–G8 |
| `decide.schema.json` | Forespørsler og svar mot Opper Decisions, med testtilfeller for mapping til `Beslutning` | G6 |
| `lagring.yaml` | Postgres-tabeller, OpenSearch-indeks og Neo4j-grafmodell | G7, G10 |

## Konvensjoner som porttestene sjekker

- **Genererte filer** skal ha en stempellinje med sha256 av kilden de er generert fra:
  `# kontrakt-sha256: <hash>` (Python/YAML) eller `// kontrakt-sha256: <hash>` (TS).
  Er stempelet utdatert, feiler porten. Da skal du generere på nytt, ikke rette stempelet.
- **Implementasjoner av grensesnitt:** Hver domenemodul eksporterer `KONTRAKT_IMPLEMENTASJONER` i sin `__init__.py`. Det er en ordbok fra navnet på grensesnittet til en liste med fabrikker. Minst én fabrikk skal lage en testfake, og fakeklassen skal ha et navn som begynner på `Falsk`.
- **Port som ikke er implementert ennå**, rapporteres som `xfail` med teksten «ikke implementert». Den blir en vanlig test i det øyeblikket modulen finnes.
