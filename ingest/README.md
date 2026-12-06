# ingest/

Offline-steg: Lovdata → Postgres (fasit), OpenSearch og Neo4j, etter `contracts/lagring.yaml` (port G10).

```sh
docker compose up -d     # Postgres, OpenSearch, Neo4j
make ingest              # = uv run python -m ingest
uv run python -m ingest --tørr          # bare parse og tell
uv run python -m ingest --steg pg,neo   # velg steg (pg, os, neo)
```

Steget er idempotent og kan kjøres på nytt. Det tar under ett minutt, og embeddings caches i Postgres
(`modell_cache`), så en ny kjøring koster ingenting hos Opper.

## Hva den gjør

| Fil | Ansvar |
|---|---|
| `lovdata.py` | Henter `gjeldende-lover.tar.bz2` (NLOD 2.0) én gang til `.data/lovdata/` og parser leddene som DOM. Endringsnotater, kapitteloverskrifter og fotnotemerker kommer ikke med. Bokstavpunkter blir med i leddet («a. …»). Eier `lag_ledd_id`. `scripts/hent-kilder` bruker `lovtekst()` herfra. |
| `henvisninger.py` | Regex for «§ 12», «§§ 10 og 11», «§ 30 tredje ledd», «første ledd», «jf. § …» og andre lover i omfang med navn. Henvisninger til lover utenfor omfang, og mål som ikke finnes, hoppes over. |
| `begreper.py` | Begrepene fra `ontology/` og `begrep_ledd`: ontologiens `lov`-annotasjon tolkes, og den manuelle tabellen `MANUELT` utvider den. |
| `konstanter.py` | Tallene i loven (dagmulkt 1 ‰, garanti 10 %/5 %/3 % …), hvert med et ordrett belegg som sjekkes mot lovteksten ved lasting. |
| `last.py` | Skriver til de tre lagrene. |
| `skjema.sql` | `CREATE TABLE IF NOT EXISTS` for alle tabellene i `lagring.yaml`, pluss `modell_cache`. |

Lovene: buofl, avhendingslova, forbrukerkjøpsloven, avtaleloven, finansavtaleloven og håndverkertjenesteloven
(`LOVER` i `lovdata.py`).

## Eierskap i de delte lagrene

- **Postgres:** ingest skriver `lov`, `ledd`, `henvisning` (`kilde = 'regex'`), `begrep_ledd` (`kilde = 'manuelt'`),
  `konstant` (`id LIKE 'LOV.%'`) og embeddings i `modell_cache`. Den sletter bare egne rader og aldri tabeller.
- **OpenSearch:** indeksen `ledd` bygges på nytt hver gang (slettes og opprettes). Embeddingmodellen står i `_meta`.
- **Neo4j:** nodene `Lov`, `Paragraf` og `Ledd` og kantene `HAR`, `HENVISER_TIL`, `REGULERER` og `BREDERE`.
  `Begrep`-noder slås sammen på `id` og slettes aldri, fordi `Playbookregel-[:GJELDER]->Begrep` kan komme fra andre.

## Konvensjoner andre moduler kan stole på

- `ledd.id` = `{LovId}/§{paragraf}/{ledd}`. Paragraf-ID (mål for `HENVISER_TIL` og `henvisning.til_type = 'paragraf'`)
  = `{LovId}/§{paragraf}`.
- `ledd.url` lenker til paragrafen: `https://lovdata.no/lov/1997-06-13-43/§18`.
- `ledd.tekst` er ordrett fra Lovdata med mellomrom slått sammen. Nummererte ledd har ikke «(2)» foran.
- `ledd.tekst_norm` følger normaliseringen i `docs/kontrakter.md` §4 (`last.normaliser`): NFC, alle anførselstegn
  til `"` og `'`, alle bindestreker og tankestreker til `-`, og mellomrom slått sammen. Ingen små bokstaver.
  `verify/` kan ikke importere ingest og må gjøre det samme.
