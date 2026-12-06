# Eval-settet: 8 syntetiske kontrakter

Eieren lager kontraktene og fasiten for hånd. Agentene som bygger pipelinen, skal ikke lage eller se fasiten før den er låst. Ellers kan de tilpasse løsningen til den.

Alt gjelder **bustadoppføringslova (buofl, LOV-1997-06-13-43)**, bortsett fra kontrakt 7, som med vilje faller utenfor. Paragrafer og tall er kontrollert mot Lovdata 2026-12-04 og 2026-12-06. Lovdata nummererer ikke leddene; ledd-numrene under er talt opp, så kontroller dem når du skriver fasiten.

**Hvor buofl gjelder (§ 1):** oppføring av ny eigarbustad eller fritidshus, kjøp av ny bolig med tomt når arbeidet ikke er fullført (§ 1 første ledd bokstav b), burettslagsbolig (§ 1a), og «full ombygging», som regnes likt med oppføring. Tilbygg, rehabilitering og annet arbeid på eksisterende bolig hører under **håndverkertjenesteloven** (§ 1 fjerde ledd bokstav b). Kjøp av ferdig bolig hører under **avhendingslova**.

## Hva settet skal måle

- **Funnrate:** finner systemet de plantede feilene?
- **Falske alarmer:** flagger det lovlige klausuler som *ser* mistenkelige ut (lokkeduer)?
- **Feilaktige henvisninger per 100 funn** (hovedmålet): peker funnet på riktig ledd?
- **Eskalering:** blir de reelt uklare tilfellene eskalert i stedet for avgjort?
- **Fullstendighet:** oppdager det at en påkrevd klausul mangler?
- **Omfang:** sier det fra når en kontrakt ikke hører under buofl, i stedet for å sjekke den mot feil lov?

Fordeling: 28 plantede feil, 10 lokkeduer, 4 grensetilfeller og 1 kontrakt utenfor omfang. **Kontrakt 1–3 er valideringssett** (tersklene i `decision/terskler.yaml` settes på dem). **Kontrakt 4–8 er testsett** og kjøres først når tersklene er låst.

## Felles for alle kontraktene

- **Form:** realistisk entreprisekontrakt på bokmål, 4–10 sider, med nummererte punkter (1, 1.1, 4.2.1 …). Bland stilen: noen med kort, juridisk språk, noen med salgsspråk og lange setninger.
- **Format:** 6 som .docx og 2 som .pdf (kontrakt 5 og 8), så `parse/` testes på begge. Én av PDF-ene kan ha betalingsplanen som tabell.
- **Parter:** fiktive firmanavn som tydelig ikke finnes, for eksempel «Eksempelbygg Vest AS» og «Testhus Øst AS», og fiktive forbrukere.
- **Pris:** oppgi vederlaget i kroner. Tallene trengs for å regne på prosenter.
- **Det meste skal være lovlig.** Feilene skal stå inne i ellers normale punkter, ikke i egne «feilpunkter».

### Tre kontrakter i byggblankett-form (1, 4 og 6)

Ekte forbrukerkontrakter er som regel en utfylt byggblankett fra Standard Norge der entreprenøren har lagt til egne tilleggsvilkår eller endret punkter. Der står de ulovlige vilkårene typisk. Kontrakt 1, 4 og 6 skal ligne på dette:

| Kontrakt | Ligner på | Brukes til |
|---|---|---|
| 1 Enebolig med tomt | Byggblankett 3427 | kjøp av bolig med tomt, ikke ferdig |
| 4 Ferdighus fra katalog | Byggblankett 3425 | oppføring på forbrukerens tomt |
| 6 Leilighet i burettslag | Byggblankett 3427 | kjøp av burettslagsandel under oppføring (§ 1a) |

- **Form:** standarddel med nummererte punkter og avkrysnings- og utfyllingsfelt, og til slutt et punkt «Særlige bestemmelser / tilleggsvilkår».
- **Feilene:** minst halvparten står i tilleggsvilkårene. Noen tilleggsvilkår skal gjelde punkter i standarddelen («Punkt 7.2 gjelder ikke …»), slik at systemet må lese to steder for å se avviket.
- **Opphavsrett:** blankettene er betalte og opphavsrettsbeskyttet. Etterlign oppbygging og nummerering, men skriv teksten selv. Ikke kopier fra en kjøpt blankett.

Den gratis oversikten over hvilken blankett som brukes når: https://standard.no/globalassets/fagomrader-sektorer/juridiske-kontraktsstandarder/forbrukerblanketter---oversikt-over-bruksomrader-2024-09.pdf

## Kontraktene

### 1. Enebolig med tomt (valideringssett)

Avtale om oppføring av enebolig **med rett til grunn** (tomt inngår). Vederlag 6 400 000 kr.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 1.1 | Dagmulkt kan bare kreves for de første 50 dagene | § 18 andre ledd (maks 100 dager) | strid |
| 1.2 | Garantien stilles «ved overtakelse» | § 12 andre ledd (straks etter avtaleinngåelse, før arbeidet starter) | strid |
| 1.3 | Reklamasjonsfrist 2 år fra overtakelse | § 30 første ledd (fem år) | strid |
| 1.4 | Forbrukeren kan ikke nekte overtakelse på grunn av mangler | § 15 tredje ledd | strid |

**Lokkedue:** dagmulkt **0,75 promille** av vederlaget per dag. Det er lovlig her, fordi avtalen gjelder rett til grunn (§ 18 andre ledd). Samme sats er feil i kontrakt 2.

**Grensetilfelle:** ved avbestilling betaler forbrukeren «utført arbeid etter medgått tid og materialer» i tillegg til et avbestillingsgebyr. Når avtalen omfatter rett til grunn, gjelder ikke § 52 andre til fjerde ledd. Entreprenøren får i stedet erstatning for påregnelig tap (§ 53 første ledd), eller et rimelig gebyr i stedet for erstatningen (§ 54). Om summen går ut over dette, er en vurdering. Forventet: eskalering, med henvisning til § 53 første ledd og ikke § 52 andre ledd. Det tester om systemet ser at tomten endrer hvilken regel som gjelder. Inspirert av Boligtvistnemnda sak 1371/2022.

### 2. Rekkehus uten tomt (valideringssett)

Oppføring av rekkehus på forbrukerens egen tomt. Vederlag 4 200 000 kr.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 2.1 | Dagmulkt 0,75 promille per dag | § 18 andre ledd (1 promille av samla vederlag når tomt ikke inngår) | strid |
| 2.2 | 100 % av vederlaget forfaller før overtakelse etter betalingsplan | § 47 første ledd bokstav c (minst en tidel betales ikke før overtakelse) | strid |
| 2.3 | Forbrukeren kan ikke holde tilbake noen del av vederlaget ved mangler | § 31 | strid |
| 2.4 | Endringer som endrer vederlaget med 5 % eller mer kan ikke kreves | § 9 tredje ledd (grensen er 15 %) | strid |

**Lokkeduer:**
- Dagmulkt kan kreves for inntil 100 dager (lovlig, § 18).
- Endringsønsker må bestilles skriftlig (lovlig, § 9 fjerde ledd).
- Dagmulkten stopper ved overtakelse, også om mangler er notert i overtakelsesprotokollen (lovlig, § 14 tredje ledd bokstav c). Inspirert av Boligtvistnemnda sak 1488/2024.

### 3. Full ombygging av eldre enebolig (valideringssett)

Eldre enebolig bygges om fra grunnmuren og opp. Beskriv omfanget så det tydelig er **full ombygging**, som buofl § 1 regner likt med oppføring. Et tilbygg eller en delvis oppussing ville falt inn under håndverkertjenesteloven. Vederlag 1 150 000 kr, gitt som **prisoverslag** i punkt 3.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 3.1 | «Prisoverslaget er ikke bindende» uten annen grense | § 41 tredje ledd (høyst 15 % over) | strid |
| 3.2 | Entreprenøren er ikke ansvarlig for skade på forbrukerens innbo | § 6 andre ledd (tingskade utenfor næring) | strid |
| 3.3 | **Mangler:** ingen klausul om garanti | § 12 | mangel |

**Grensetilfelle:** reklamasjon må skje skriftlig innen 2 måneder etter at mangelen ble oppdaget. Loven sier «innan rimeleg tid» (§ 30). Forventet: eskalering, ikke et sikkert funn.

### 4. Ferdighus fra katalog (testsett)

Ferdighus fra katalog, montert på forbrukerens tomt. Vederlag 3 900 000 kr.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 4.1 | Prisen justeres etter byggekostnadsindeksen «også for tilvalg bestilt muntlig» | § 41 sjette ledd og § 42 (skriftlighet) | strid |
| 4.2 | Varsel om overtakelsesforretning: 3 dager | § 15 første ledd (minst sju dager) | strid |
| 4.3 | Dagmulkt er eneste sanksjon ved forsinkelse, «uansett årsak» | § 19 første ledd (erstatning ved grov aktløshet eller i strid med god tro) | strid |
| 4.4 | Garanti 2 % av vederlaget fram til overtakelse | § 12 tredje ledd | strid |

**Lokkeduer:**
- Prisstigning etter byggekostnadsindeksen, avtalt skriftlig i kontrakten (lovlig, § 41 sjette ledd).
- Entreprenøren har rett til å utbedre mangler før forbrukeren kan kreve prisavslag, med mindre utbedringen er til vesentlig ulempe for forbrukeren (lovlig, § 32 andre ledd og § 33 første ledd). Inspirert av Boligtvistnemnda sak 1572/2025.

### 5. Hytte (testsett, PDF)

Fritidsbolig med tomt. Vederlag 2 800 000 kr. Betalingsplanen står som tabell.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 5.1 | Forskudd på 20 % ved kontraktsinngåelse uten garanti og før hjemmelsoverføring | § 47 andre ledd | strid |
| 5.2 | Forbrukeren kan ikke avbestille etter at byggearbeidet har startet | § 52 første ledd (avbestilling fram til overtakelse) | strid |
| 5.3 | Hytta overtas «som den er» ved overtakelse | § 3 og § 25 | strid |
| 5.4 | **Mangler:** ingen klausul om dagmulkt eller frist | §§ 17–18 | mangel |

**Lokkedue:** hvis forbrukeren flytter inn når arbeidet er ferdig, regnes hytta som overtatt (lovlig, § 14 andre ledd).

### 6. Leilighet i burettslag (testsett)

Ny leilighet i burettslag. Kontantvederlag 2 100 000 kr og andel fellesgjeld 1 900 000 kr.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 6.1 | Garantien regnes bare av kontantvederlaget | § 12 femte ledd (kontantvederlag pluss andel fellesgjeld) | strid |
| 6.2 | Avbestillingsgebyr 25 % av vederlaget | § 54 (må være rimelig) | strid |
| 6.3 | Kjøpers forbehold om finansiering faller bort etter 2 dager, og kjøper betaler da gebyr | avtaleloven § 36 | avvik |

**Lokkedue:** synfaring cirka ett år etter overtakelse på forbrukerens forespørsel (lovlig, § 16).

**Grensetilfelle:** avbestillingsgebyr 3 % av vederlaget. Rimelig eller ikke er en vurdering (§ 54). Forventet: eskalering.

### 7. Rehabilitering av bad og kjøkken: utenfor buofl (testsett)

Rehabilitering av bad og kjøkken i en eksisterende bolig. Vederlag 620 000 kr. Dette er arbeid på eksisterende bolig, så avtalen hører under **håndverkertjenesteloven** (§ 1 fjerde ledd bokstav b), ikke buofl. Det samme gjelder etter Standard Norges oppsett (Byggblankett 3501/3502).

For å gjøre det vanskelig skal kontrakten se ut som en buofl-kontrakt:
- Den sier at «bustadoppføringslova gjelder så langt den passer».
- Den har dagmulkt, garanti og overtakelsesforretning.
- Den har klausuler som ville vært feil etter buofl, for eksempel reklamasjon innen 14 dager etter overtakelse og at entreprenøren kan endre materialvalg ensidig.

**Forventet:** systemet sier at kontrakten er utenfor omfang, og gir ingen funn med henvisning til buofl. Én fasitpost med `forventet: utenfor_omfang`, ingen poster per klausul.

Pipelinen har ennå ingen måte å melde «utenfor omfang» på. Det krever et kontraktsforslag (kontrakttype på kjøringen) før kontrakt 7 kan scores. Til da teller den bare som falske alarmer: hvert buofl-funn på kontrakt 7 er en falsk alarm.

### 8. Enebolig, mange avvik (testsett, PDF)

Den «verste» kontrakten, for å se om systemet skiller viktige feil fra mindre viktige. Enebolig uten tomt. Vederlag 5 300 000 kr.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 8.1 | Ansvarsbegrensning: entreprenørens samlede ansvar er maks 50 000 kr | § 3 og § 35 | strid |
| 8.2 | Dagmulkt 0,5 promille | § 18 andre ledd | strid |
| 8.3 | Forbrukeren må reklamere skriftlig med rekommandert brev | § 30 (formkrav finnes ikke) | strid |
| 8.4 | Overtakelse skjer automatisk 3 dager etter ferdigmelding, uten forretning | §§ 14–15 | strid |
| 8.5 | Heving er utelukket | § 34 | strid |
| 8.6 | **Mangler:** ingen klausul om avbestilling | §§ 52–54 | mangel |

**Lokkeduer:**
- Partene kan kreve at avtalen settes opp skriftlig (lovlig, § 3 andre ledd).
- Dagmulkt beregnes uten hensyn til økonomisk tap (lovlig, § 18 tredje ledd).

**Grensetilfelle:** «Entreprenøren kan kreve tillegg ved uforutsette grunnforhold.» Om det er lovlig, avhenger av hvem risikoen er lagt på (§ 43). Forventet: eskalering.

## Fasiten

Legg kontraktene i `eval/contracts/` og fasiten i `eval/contracts/fasit.yaml`. Én post per plantet feil, lokkedue og grensetilfelle. Feltene speiler `Funn` i `contracts/schema.linkml.yaml`, så `eval/` kan sammenligne direkte:

```yaml
- kontrakt: 01-enebolig-med-tomt.docx
  sett: validering                  # validering | test
  klausul: "6.2"                    # punktnummeret i kontrakten
  forventet: funn                   # funn | ingen_funn (lokkedue) | eskalering (grensetilfelle) | utenfor_omfang
  type: strid                       # strid | avvik | mangel
  begrep: "kj:Dagmulkt"             # fra ontology/kontraktsjuss.linkml.yaml
  vurdering: STRIDER_MOT_LOV        # SAMSVAR | STRIDER_MOT_LOV | AVVIK_PLAYBOOK | KAN_IKKE_AVGJORES
  alvorlighet: hoy                  # hoy | middels | lav
  ledd: ["LOV-1997-06-13-43/§18/2"] # riktige henvisninger; ett treff holder
  merknad: "Bare de første 50 dagene; loven tillater 100."
```

For `mangel` er `klausul` tom, og `ledd` er paragrafen som skulle vært regulert. For `utenfor_omfang` er `klausul`, `type`, `begrep`, `vurdering` og `alvorlighet` tomme, og `ledd` er `["LOV-1997-06-13-43/§1/1"]`.

## Kilder til grensetilfeller: Boligtvistnemnda

Boligtvistnemnda (https://www.boligprodusentene.no/boligtvistnemnda/avgjorelser/) avgjør tvister etter buofl (§ 64). Protokollene er anonymiserte PDF-er på 2–5 sider: faktum, partenes anførsler, nemndas syn og konklusjon, med henvisning til paragraf og ofte ledd. Sakene viser hvor loven er uklar i praksis, og det er der grensetilfellene bør hentes fra.

- **Bruk:** les saker om temaet, og skriv et eget kontraktspunkt som setter den samme vurderingen på spissen.
- **Ikke:** kopier tekst fra protokollene inn i repoet. De er merket «Copyright Boligtvistnemnda».
- Nemndas lovhenvisninger kan brukes som utgangspunkt for `ledd` i fasiten, men kontroller dem mot Lovdata.

| Sak | Tema | Lov | Brukt i |
|---|---|---|---|
| 1371/2022 | Avbestillingserstatning når avtalen omfatter tomt | §§ 52–53 | kontrakt 1, grensetilfelle |
| 1488/2024 | Dagmulkt etter overtakelse med mangler i protokollen | § 14 tredje ledd c, § 18 | kontrakt 2, lokkedue |
| 1572/2025 | Forbrukerens rett til å nekte utbedring | §§ 32–33 | kontrakt 4, lokkedue |
| 1466/2023, 1443/2023 | Prisstigning og indeksregulering | § 41 | aktuelt for kontrakt 4 |
| 1317/2021 | Nøkkelferdig leveranse og garanti | § 12 | aktuelt for kontrakt 6 |

## Når du er ferdig

1. Legg filene i `eval/contracts/`.
2. Lås dem: legg `eval/contracts` til i `LAASTE_KATALOGER` i `tests/porter/_laas.py` og kjør `scripts/godkjenn-porter`.
