# Eval-settet: 8 syntetiske kontrakter

Eieren lager kontraktene og fasiten for hånd. Agentene som bygger pipelinen, skal ikke lage eller se fasiten før den er låst. Ellers kan de tilpasse løsningen til den.

Alt gjelder **bustadoppføringslova (buofl, LOV-1997-06-13-43)**. Paragrafer og tall er kontrollert mot Lovdata 2026-12-04. Lovdata nummererer ikke leddene; ledd-numrene under er talt opp, så kontroller dem når du skriver fasiten.

## Hva settet skal måle

- **Funnrate:** finner systemet de plantede feilene?
- **Falske alarmer:** flagger det lovlige klausuler som *ser* mistenkelige ut (lokkeduer)?
- **Feilaktige henvisninger per 100 funn** (hovedmålet): peker funnet på riktig ledd?
- **Eskalering:** blir de reelt uklare tilfellene eskalert i stedet for avgjort?
- **Fullstendighet:** oppdager det at en påkrevd klausul mangler?

Fordeling: cirka 30 plantede feil, 10 lokkeduer og 4 grensetilfeller. **Kontrakt 1–3 er valideringssett** (tersklene i `decision/terskler.yaml` settes på dem). **Kontrakt 4–8 er testsett** og kjøres først når tersklene er låst.

## Felles for alle kontraktene

- **Form:** realistisk entreprisekontrakt på bokmål, 4–10 sider, med nummererte punkter (1, 1.1, 4.2.1 …). Bland stilen: noen med kort, juridisk språk, noen med salgsspråk og lange setninger.
- **Format:** 6 som .docx og 2 som .pdf (kontrakt 5 og 8), så `parse/` testes på begge. Én av PDF-ene kan ha betalingsplanen som tabell.
- **Parter:** fiktive firmanavn som tydelig ikke finnes, for eksempel «Eksempelbygg Vest AS» og «Testhus Øst AS», og fiktive forbrukere.
- **Pris:** oppgi vederlaget i kroner. Tallene trengs for å regne på prosenter.
- **Det meste skal være lovlig.** Feilene skal stå inne i ellers normale punkter, ikke i egne «feilpunkter».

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

### 3. Tilbygg på eksisterende bolig (valideringssett)

Tilbygg og ombygging. Vederlag 1 150 000 kr, gitt som **prisoverslag** i punkt 3.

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

**Lokkedue:** prisstigning etter byggekostnadsindeksen, avtalt skriftlig i kontrakten (lovlig, § 41 sjette ledd).

### 5. Hytte (testsett, PDF)

Fritidsbolig med tomt. Vederlag 2 800 000 kr. Betalingsplanen står som tabell.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 5.1 | Forskudd på 20 % ved kontraktsinngåelse uten garanti og før hjemmelsoverføring | § 47 andre ledd | strid |
| 5.2 | Forbrukeren kan ikke avbestille etter at byggearbeidet har startet | § 52 første ledd (avbestilling fram til overtakelse) | strid |
| 5.3 | Hytta overtas «som den er» ved overtakelse | § 3 og § 25 | strid |
| 5.4 | **Mangler:** ingen klausul om dagmulkt eller frist | §§ 17–18 | mangel |

### 6. Leilighet i burettslag (testsett)

Ny leilighet i burettslag. Kontantvederlag 2 100 000 kr og andel fellesgjeld 1 900 000 kr.

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 6.1 | Garantien regnes bare av kontantvederlaget | § 12 femte ledd (kontantvederlag pluss andel fellesgjeld) | strid |
| 6.2 | Avbestillingsgebyr 25 % av vederlaget | § 54 (må være rimelig) | strid |
| 6.3 | Kjøpers forbehold om finansiering faller bort etter 2 dager, og kjøper betaler da gebyr | avtaleloven § 36 | avvik |

**Lokkedue:** synfaring cirka ett år etter overtakelse på forbrukerens forespørsel (lovlig, § 16).

**Grensetilfelle:** avbestillingsgebyr 3 % av vederlaget. Rimelig eller ikke er en vurdering (§ 54). Forventet: eskalering.

### 7. Rehabilitering av bad og kjøkken (testsett)

Rehabilitering uten tomt og uten ny bolig. Vederlag 620 000 kr. Sjekk at vederlaget er over 2 G, ellers gjelder ikke garantikravet (§ 12 første ledd).

| # | Plantet feil | Lov | Type |
|---|---|---|---|
| 7.1 | Entreprenøren kan endre materialvalg ensidig uten prisavslag | § 25 første ledd (avvik fra avtalen er mangel) | strid |
| 7.2 | Reklamasjon må skje innen 14 dager etter overtakelse, ellers tapes retten | § 30 første og andre ledd | strid |
| 7.3 | Forbrukeren betaler for befaring og prosjektering selv om avtalen ikke blir inngått, uten at dette var opplyst | § 44 | strid |
| 7.4 | All kommunikasjon skjer bare via entreprenørens app, uten samtykke | § 6a | avvik |

**Lokkedue:** innflytting regnes som overtakelse når arbeidet er ferdig (lovlig, § 14 andre ledd).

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
  forventet: funn                   # funn | ingen_funn (lokkedue) | eskalering (grensetilfelle)
  type: strid                       # strid | avvik | mangel
  begrep: "kj:Dagmulkt"             # fra ontology/kontraktsjuss.linkml.yaml
  vurdering: STRIDER_MOT_LOV        # SAMSVAR | STRIDER_MOT_LOV | AVVIK_PLAYBOOK | KAN_IKKE_AVGJORES
  alvorlighet: hoy                  # hoy | middels | lav
  ledd: ["LOV-1997-06-13-43/§18/2"] # riktige henvisninger; ett treff holder
  merknad: "Bare de første 50 dagene; loven tillater 100."
```

For `mangel` er `klausul` tom, og `ledd` er paragrafen som skulle vært regulert.

## Når du er ferdig

1. Legg filene i `eval/contracts/`.
2. Lås dem: legg `eval/contracts` til i `LAASTE_KATALOGER` i `tests/porter/_laas.py` og kjør `scripts/godkjenn-porter`.
