# Utviklingssett: syntetiske kontrakter

Kontrakter å bygge og teste pipelinen på, med en fasit som alle kan se. Settet er **ikke** eval-settet. Eval-settet ligger låst i `eval/contracts/`, og fasiten der skal agentene ikke se. Feilene her er med vilje andre enn i eval-settet.

| Fil | Innhold |
|---|---|
| `scenarier.yaml` | Hva hver kontrakt skal handle om, og postene som er plantet i den. Dette er kilden. |
| `<id>.docx` / `<id>.pdf` | Kontrakten, slik `parse/` får den. |
| `<id>.md` | Den samme kontrakten i Markdown, for lesing og diff. |
| `fasit.yaml` | Én post per plantet feil, lokkedue eller grensetilfelle, med punktnummer og et ordrett utdrag. Formatet er det samme som i eval-fasiten (`docs/eval-kontrakter.md`). |
| `rapport.md` | Resultatet av en uavhengig kontroll: en egen codex-kjøring som ikke så fasiten, har lest kontraktene. |

## Kontraktene

| Id | Type | Format | Tester særlig |
|---|---|---|---|
| U1 | Ferdighus på egen tomt, byggblankett-form (3425) | docx | Garantiens varighet, overtakelse når forbrukeren uteblir, grense for tilbakehold |
| U2 | Hytte på egen tomt | pdf | Betalingsplan i tabell (forskudd etter § 47), ettårsbefaring, endringer |
| U3 | Full ombygging | docx | Reklamasjon etter overtakelse, dobbel avbestillingserstatning. Lokkedue: avtalt grense for prisoverslag (§ 41 tredje ledd andre punktum) |
| U4 | Mindre arbeid under 2 G (3426 A) | docx | Dagmulkt under minstegrensen på 0,5 % av G (krever regning), fristforlengelse. Lokkedue: ingen garanti |
| U5 | Bygging etter tomtekjøp (3429 B) | pdf | Garanti og betaling når avtalen gjelder rett til grunn. Grensetilfelle: 0,75 promille |
| U6 | Tak og etterisolering | docx | Hører under håndverkertjenesteloven, ikke buofl |

## Lage settet på nytt

```sh
uv run scripts/hent-kilder                                   # kildene og lovteksten, én gang
uv run scripts/generer-kontrakter                            # alle; gjenbruker tidligere svar
uv run scripts/generer-kontrakter --ny --bare U2-hytte-egen-tomt   # skriv én på nytt
```

Generatoren bruker codex exec, som krever innlogget Codex-profil, og i tillegg pandoc og LibreOffice. Før en ny kontrakt brukes, les `rapport.md` og sjekk manuelt hver rad merket **avvik** eller **ekstra**. Et **ekstra**-funn som eieren godtar, føres inn under `funnet_etterpa` i `scenarier.yaml` med klausul og ordrett utdrag. Da kommer det med i fasiten uten at kontrakten skrives på nytt.
