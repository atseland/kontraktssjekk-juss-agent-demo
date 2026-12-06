# retrieval/

Kandidatledd for en klausul: begrep + søk + graf (inntil 60) → rerank → topp `maks` (≤ 30). Leser bare fra lagrene
ingest/ har fylt. Kontrakt: `SearchBackend`, `GraphStore`, `Reranker`, `Retriever` og `FABRIKKER` i
`contracts/protocols.py`, `contracts/lagring.yaml`, port G7. `docs/kontrakter.md` §4.

```python
from retrieval import lag_ekte_retriever, hent_ledd
r = lag_ekte_retriever()                     # OpenSearch + Neo4j + Opper-rerank + Postgres fra config
kandidater = r.finn_kandidater(klausul, ["kj:Dagmulkt"])
r.kostnad.sum_usd                            # Opper-kostnad (embedding + rerank)
hent_ledd("LOV-1997-06-13-43/§18/2")         # Ledd fra Postgres; for verify.lag_verifier(beslutning, ledd)
```

| Fil | Innhold |
|---|---|
| `konstanter.py` | `OPENSEARCH_INDEKS`, `MAKS_KANDIDATER = 30`, `POOL = 60`, `NEO4J_RELASJONER` |
| `retriever.py` | `Kandidatretriever`, `lag_retriever(sok, graf, rerank)`, `lag_ekte_retriever(lover=None)` |
| `sok.py` | `OpenSearchSok`: BM25 og kNN (embedding via Opper) slått sammen med RRF |
| `graf.py` | `Neo4jGraf`: `ledd_for_begrep`, `utvid`, `pakrevde_begreper` |
| `rerank.py` | `OpperReranker`: Opper `/v3/rerank` |
| `ledd.py` | `hent_ledd`, `hent_ledd_mange` (Postgres), `ledd_fra_indeks` |
| `opper.py` | `OpperHttp` (lat httpx-klient, nøkkel via `config.opper_nokkel()`), `Kostnadsteller` |
| `falsk.py` | `FalskSok`, `FalskGraf`, `FalskReranker`, `FalskRetriever` |
| `royktest.py` | Kvalitetsprøven under, mot de levende lagrene og Opper |

## Valg

- **Kandidatmengden** bygges i denne rekkefølgen og kuttes ved 60: ledd koblet til begrepene, de 40 beste søketreffene,
  naboer via `HENVISER_TIL` fra begrepsleddene og de 8 beste treffene, resten av søketreffene. Et ledd fra flere steder
  får alle kildene i `kilder`. Reranker bestemmer rekkefølgen ut; `score` blir relevance_score fra reranker.
- **Begreper i søket er et løft, ikke et filter.** Som filter kunne søket bare finne de 90 leddene som alt er koblet
  til et begrep. `lover` (LovId-er) er et hardt filter, som prefiks på `id`, fordi indeksen bare har `lov_kort`.
- **Hybrid** gjøres i koden (RRF), ikke med OpenSearch sin `hybrid`-spørring: den krever en søkepipeline (skriving
  til klyngen) og skjuler hvilket ben treffet kom fra. kNN bruker k = 100.
- **`ledd_for_begrep`** tar med ledd for bredere begreper (`BREDERE`, inntil to steg; i dag bare Dagmulkt → Frist).
- **`utvid`** følger `HENVISER_TIL` begge veier. Peker kanten på en `Paragraf`, tas leddene i paragrafen med; ledd som
  viser til paragrafen leddet står i, regnes som innkommende. Høyst 12 naboer per ledd, så hyppig henviste ledd ikke
  fyller mengden. `graf_sti` har bare LeddId-er.
- **`pakrevde_begreper`** leses fra Neo4j: bare `Begrep`-nodene har `pakrevd_i` (Postgres har ingen begrepstabell).
- **Lover:** `lag_ekte_retriever()` søker i alle lovene i lagrene. Det trengs for kontrakter etter
  håndverkertjenesteloven (U6). `lag_ekte_retriever(lover=["LOV-1997-06-13-43"])` avgrenser til buofl.
- **Ledd fra indeksen** får `lov_id`, `ledd_nr` og `url` avledet av ID-en (indeksen har dem ikke). Integrasjonstesten
  sjekker at det gir samme `Ledd` som Postgres for alle 1 217 ledd.

## Kvalitetsprøve (2026-12-06)

Seks klausuler fra `samples/contracts/*.md`. Riktig ledd ble satt fra lovteksten i Postgres før kjøringen.
Plass blant de 30, alle lover / bare buofl:

| Klausul | Begrep | Riktig ledd | Plass |
|---|---|---|---|
| U1 10.3 dagmulkt 1 ‰ | kj:Dagmulkt | § 18 (2) | 3 / 3 |
| U1 15.2 garanti 10 %/5 %, tre år | kj:Garanti | § 12 (3) | 2 / 2 |
| U2 7.3 betalingsplan, 15 % ved kontrakt | kj:Forskudd | § 47 (1) | 3 / 2 |
| U1 11.1.2 overtakelse når forbrukeren uteblir | kj:Overtakelse | § 15 (2) | 1 / 1 |
| U3 10.1 reklamasjon | kj:Mangel | § 30 (1) | 1 / 1 |
| U3 11.2 avbestillingsgebyr 10 % | kj:Avbestilling | § 52 (2) og (3) | 5 og 13 / 4 og 13 |

§ 18 (2) har satsen, minstesatsen og taket på 100 dager, som U1 10.3 handler om; §§ 18 (1) og (3) var plass 1 og 2.
Uten begrep (`begreper=[]`) ble plassene de samme (± 1). Kostnad ca. $0.0013 per `finn_kandidater` (nesten alt er
rerank av 60 ledd), 0,2–2,9 s per kall. Med tre begreper (Mangel, Erstatning, Overtakelse) fyller begrepsleddene 40
av 60 plasser; 7 av de 30 ut kom bare fra søket, og § 15 (2) var fortsatt nummer 1. Det lengste leddet (2 250 tegn)
går gjennom rerank uten feil. Kjør på nytt med `uv run python -m retrieval.royktest` (ca. $0.035).

## Ikke gjort / kjente svakheter

- `OPENSEARCH_INDEKS` er en kopi av `ingest.last.indeks_definisjon()` (retrieval kan ikke importere ingest).
  `tests/retrieval/test_retrieval_integrasjon.py` sammenligner kopien med den levende indeksen.
- Synonymfilteret fra SKOS som `docs/kontrakter.md` §6 nevner, finnes ikke i indeksen; tekst bruker bare `norwegian`.
- Embeddingen av spørringen caches bare i minnet for prosessen, ikke i `modell_cache`.
- Opper-økter (`/v3/session/…`) er ikke brukt; kostnaden telles i `Kostnadsteller`.

## Tester

```sh
uv run pytest tests/retrieval            # enhet (faker, MockTransport) + integrasjon mot lagrene (hoppes over uten)
```
