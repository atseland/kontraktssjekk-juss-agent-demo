# parse/

`DocumentParser.parse(fil, filnavn) -> Kontrakt` for .docx og .pdf. Kontrakten får ny ULID, sha256 av fila og `type = buofl_oppforing`.

| Fil | Ansvar |
|---|---|
| `avsnitt.py` | Fil → avsnitt (tekst med fet/ikke fet) og tabeller |
| `klausuler.py` | Avsnitt → klausuler etter punktnumrene |
| `parser.py` | `KontraktParser` (ekte) og `FalskDocumentParser` (testfake, ren tekst) |

## Lesing

**.docx:** python-docx, ikke Docling. Ankeret skal være indeksen i python-docx `Document.paragraphs`, og avkrysningen (☒/☐) i pandoc-dokumenter finnes bare i nummereringsdefinisjonen (`lvlText`), som Docling ikke gir. Listeavsnitt får merket foran seg: ☒/☐, `•`, eller tallet/bokstaven for nummererte lister.

**.pdf:** Teksten bygges av tegnenes posisjon (pypdfium2): tegnene grupperes i linjer etter grunnlinja og sorteres på x, og avsnitt brytes ved punktnummer i fet skrift, ny skriftstørrelse eller stor linjeavstand. Docling (uten OCR, bare tekst-PDF) brukes til å finne tabellene og rutenettet deres. Grunnen er at Docling sin tekst slår sammen og deler avsnitt på tvers av punkter og plasserer ☒/☐ feil når de står i en annen font. Celleteksten bygges også av tegnposisjon, fordi Docling iblant flytter en linje i en høy celle til neste rad.

Skannede PDF-er (uten tekstlag) støttes ikke.

## Klausuler

- En klausul starter i en overskrift som begynner med et nummer (`7 Forsinkelse`), eller i et avsnitt som begynner med et nummer i fet skrift (`**7.3 Dagmulkt.** …` eller `**1.1** …`), eller i et avsnitt som begynner med et punktnummer med flere nivåer i vanlig skrift (`9.9 For å sikre …`). Et enkelt tall i vanlig skrift (`2 uker …`) starter ingen klausul. I PDF starter en linje med et slikt punktnummer også et nytt avsnitt når linja før slutter med punktum eller kolon, også over sideskift.
- Nummeret må være større enn forrige punkt og høre til samme eller neste hovedpunkt. Ellers er det vanlig tekst.
- `overskrift`: teksten etter nummeret i en overskrift, eller den fete teksten etter nummeret (`Dagmulkt`). Ingen fet tittel gir `None`.
- `tekst`: hele klausulens egen tekst slik den står, med nummer og tittel, avsnitt skilt med linjeskift. En overordnet klausul har bare sin egen tekst (overskriften og det som står før første underpunkt), så ingen tekst vurderes to ganger.
- Tabeller står i teksten til klausulen de hører til, én rad per linje med celler skilt av ` | `.
- `sti`: etikettene (`nummer overskrift`) til de overordnede punktene som finnes, pluss klausulen selv. Mangler et mellomnivå (U1 har 6.4.1 uten 6.4), hoppes det over.
- **Innledning:** tekst før første punkt (tittel, kontraktsnummer) blir klausul `0` med overskrift «Innledning».
- **Vedlegg:** en unummerert overskrift som starter med «Vedlegg» etter punktene, starter klausul `0.1`, `0.2` … med overskriften som tittel. `KlausulId` tillater bare tall, så `0`-rommet er reservert for tekst utenfor de nummererte punktene. (Forslag fra agenten, ikke besluttet av eieren.)

## Anker

`Anker(fra_avsnitt, til_avsnitt)` er første og siste avsnitt klausulen dekker, begge med.
- **.docx:** indeks i python-docx `Document.paragraphs` (tabeller teller ikke). `output/` finner avsnittene igjen med samme liste.
- **.pdf:** løpenummer i lista over avsnitt parseren bygde av PDF-en (tabeller teller ikke). Det kan ikke slås opp i PDF-en; `output/` bygger en ny .docx av klausulene for PDF-kilder og bruker ikke ankeret.
- En klausul som bare består av en tabell, ankres i avsnittet før tabellen.

## Tester

`tests/parse/` parser U1–U6 i `samples/contracts/` og sjekker at punktnumrene og teksten (normalisert) er de samme som i .md-versjonen. Kjente avvik står i `KJENTE_AVVIK` i testen.

## Kjente begrensninger

- PDF-tabell som brytes over sideskift med gjentatt tabellhode (U5 13.1): fortsettelsen av en rad havner i hodet på neste side.
- Signaturtabell i U5 14.1: navnerad og streker slås sammen til én rad.
- Overskrifter i PDF kjennes igjen på større skrift enn brødteksten. Et dokument der overskriftene har samme størrelse som brødteksten, får overskriftene bare som fet tekst.
- Pakken heter `parse`, det samme som PyPI-pakken `parse` (avhengighet av linkml). Repoet må stå først i `sys.path` (som det gjør med `pytest` og `python -m` fra roten).
