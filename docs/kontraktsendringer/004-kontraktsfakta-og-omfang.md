# 004: Fakta for hele kontrakten, og varsel om at kontrakten kan være utenfor buofl

**GODKJENT 2026-12-08** av Codex på vegne av eieren (runde 5). Eieren valgte retningen (B5 og B6) 2026-12-08 og delegerte godkjenningen til Codex. Utformingen er agentens
forslag. Endringene er lagt inn i `contracts/`.

Runde 2. Codex avviste runde 1, og forslaget er nå mindre. Det har ingen nye enum-verdier i `Vurdering` eller
`Funntype`, ingen endring i api.openapi.yaml, ingen ny Verifier-metode og ingen stopp. Se «Endret etter runde 1».

## Problemet

`hent_fakta(klausul, begrep)` ser bare én klausul. Det som står andre steder i kontrakten, vet ingen:

- **Vederlaget** (`vederlag_kr`): garantiplikten etter § 12 gjelder bare over 2 G. Garantireglene R-GA-01–03 gir
  derfor aldri brudd. R-DM-03 og R-DM-04 trenger vederlaget når klausulen bare oppgir en sats.
- **Rett til grunn** (`omfatter_rett_til_grunn`, § 1 første ledd bokstav b): avgjør om § 12 (3) eller (4)
  gjelder, og hvilken dagmulktsats som er minstekravet.
- **Om buofl gjelder i det hele tatt:** en takjobb på et eksisterende hus (U6) vurderes nå etter feil lov uten
  noe varsel.

DagmulktFakta og GarantiFakta i ontologien har allerede feltene `vederlag_kr` og `omfatter_rett_til_grunn`.
Det som mangler, er et steg som henter dem fra hele kontrakten.

**Testet uten nett** (U5 7.2, garanti 3 % etter overtakelse):

- Uten de to feltene gir reglene ingen brudd. Nå avgjør Jev klausulen, med feil ledd (§ 12 (3)).
- Med `vederlag_kr = 6 500 000` og `omfatter_rett_til_grunn = true` gir R-GA-02 brudd med § 12 (4), som er fasit.

U5 5.3 påvirkes ikke. Den fanges av R-DM-02 på `grunnlag`.

## Endringen i låste filer

- **`contracts/protocols.py`:** ny metode `LLMClient.hent_kontraktsfakta(kontrakt: Kontrakt) -> Kontraktsfakta`.
- **`contracts/temporal.yaml`:** ny aktivitet `hent_kontraktsfakta`, rett etter `parse_kontrakt`.
  - modul llm, `nokkel: kjoring`
  - inn `[Kontrakt]`, ut `Kontraktsfakta`
  - tidsavbrudd 120 s, 3 forsøk
- **`contracts/schema.linkml.yaml`** (versjon 1.1.0):
  - Ny klasse `Kontraktsfakta`:
    - `kontrakt_id`
    - `vederlag_kr`
    - `omfatter_rett_til_grunn`
    - `omfang`, påkrevd, med verdiene `innenfor`, `utenfor` eller `uavklart`
    - `omfang_begrunnelse`
    - `sitater`: en liste av `Feltsitat`, det vil si felt pluss ordrett tekst fra kontrakten
  - Ny enum `Omfang`.

Hvorfor schema og ikke ontologien: temporal.yaml kan bare bruke klasser fra schema (og Fakta), og faktaene
gjelder hele kontrakten, ikke ett begrep.

**Versjon:** Endringen legger til en klasse og en enum. Ingen eksisterende felt eller verdier endres, og
API-svarene er uendret. Derfor er det en mindre versjon etter § 9.

## Hvordan faktaene brukes (ikke låst, bygges etter godkjenning)

**Kildekontroll** (runde 3, etter Codex' F1). Kontrollen ligger i verify/, som eier sitatkontrollen, og
review/ kaller den. Et felt brukes bare når alle tre vilkårene holder:

1. Et `Feltsitat` for feltet finnes ordrett i kontrakten.
2. Verdien står i sitatet. For `vederlag_kr` betyr det at beløpet står der.
3. For `vederlag_kr` (runde 5, etter Codex' F1): beløpet må være bundet til en total i samme utsagn
   eller tabellrad. Det betyr at sitatet
   - har nøyaktig ett kronebeløp, og det er lik `vederlag_kr`
   - inneholder en av frasene «samlet vederlag», «samla vederlag», «avtalt vederlag», «fastpris»,
     «kontraktssum» eller «totalpris»
   - ikke inneholder «ekskl», «eksklusiv», «garanti», «grunnbeløp», «G», «forskudd» eller «dagmulkt»

   Utfall i testkontraktene:

   | Sitat | Resultat | Hvorfor |
   |---|---|---|
   | Garantibeløpet i U5 7.2 | Avvist | «garanti» |
   | Byggedelen i U5 9.2 | Avvist | ingen frase |
   | 2 G i U4 | Avvist | «G» |
   | «Fastpris ekskl. merverdiavgift» i U4 | Avvist | «ekskl» |
   | Flere rader med tomtepris og total i U5 | Avvist | to beløp |
   | Fastpris inkl. mva i U4 (210 000 kr) | Godtatt | |
   | Vederlagsradene i U1, U2, U5 og U6 | Godtatt | |

Felt som ikke består, regnes som ukjente. Det gir samme resultat som i dag: ingen regel slår til.
Gjenstående risiko: et for høyt vederlag kan gi et garantifunn som ikke skulle vært der. Funnet viser
vederlaget i begrunnelsen og går gjennom vanlig sitatkontroll mot loven, så advokaten ser grunnlaget.

**Vederlag og rett til grunn.** review/ fyller tomme `vederlag_kr` og `omfatter_rett_til_grunn` i hver Fakta før
`sjekk_regler`. Det klausulen selv sier, vinner. Lovreglene i verify/ er uendret, og de avgjør.

**Omfang** er bare et varsel. Gjennomgangen fortsetter alltid.

- Er `omfang` lik `utenfor` eller `uavklart` og støttet av et kontrollert sitat, legger review/ til ett
  kontraktsnivåfunn:
  - `klausul_id = null`
  - vurdering `KAN_IKKE_AVGJORES`
  - begrep `kj:Virkeomrade`, et nytt begrep i ontologien (lov «buofl § 1») som ikke klassifiseres per klausul
  - status `uverifisert`, så advokaten tar stilling
  - begrunnelsen er `omfang_begrunnelse`, eller en fast tekst når den mangler (etter F2)
- Funnet skiller ikke mellom delarbeid i en nyoppføring og arbeid på en eksisterende bolig. Den vurderingen
  er modellens, og advokaten avgjør. Dette tar hensyn til Codex' innvending om at en regel for «annet arbeid»
  ville tatt med for mye (jf. HR-2022-1980-A).

**Avspilling.** Den nye aktiviteten legges bak `workflow.patched("kontraktsfakta")`, så eldre historikk
(`review/historikk/*.json`) spilles av uten feil (G4).

**Etter godkjenning, i samme commit:**

- `make schema` (G9-stemplene)
- `hent_kontraktsfakta` i llm/ og i FalskLLM
- `AKTIVITETER` og `AKTIVITETSVALG` i review/ (G4 og G5)
- `docs/kontrakter.md`: grensesnittene og rutingen

## Endret etter runde 1

| Innvending fra Codex | Svar i runde 2 |
|---|---|
| Stopp på uverifiserte fakta | Ingen stopp. Feltene brukes bare med ordrett kontraktssitat. |
| R-OM-01 for bred | Regelen og `Arbeidstype` er fjernet. Modellen sier `innenfor`, `utenfor` eller `uavklart`, og det blir bare et varsel. |
| Nye enum-verdier brøt API 1.x | Fjernet. Funnet bruker `KAN_IKKE_AVGJORES`, og api.openapi.yaml er uendret. |
| To nye aktiviteter | Én. |
| Runde 2–4, F1: et ordrett sitat kan gi feil verdi | Beløpet må være bundet til en total i samme utsagn eller rad: ett beløp, en totalfrase, ikke ekskl. mva. |
| Runde 2, F2: begrunnelsen kan mangle | Fast tekst når den mangler. |

## Forbrukere som påvirkes

- **review/ og llm/:** nye implementasjoner, listet over.
- **api/, web/, assistant/ og eval/:** ingen endring. Funnet med `klausul_id = null` er en form api/ allerede viser.

**Brytende:** nei.

## Q1, avgjort av agenten (eieren delegerte)

Gjennomgangen fortsetter med et varsel øverst (det som før het Q1b). Agenten anbefalte opprinnelig stopp
(Q1a), men stopp krever sikrere fakta enn en modellvurdering. Codex' innvending i runde 1 avgjorde det.

## Avvik i implementasjonen (agentens valg)

- `kj:Virkeomrade` er ikke lagt inn i ontologien. Det er bare begrepet på varselfunnet. Lagt inn i ontologien
  ville det blitt et alternativ i `klassifiser` for hver klausul.
- Bare `omfang = utenfor` gir varsel, ikke `uavklart`. Ellers kunne vanlige kontrakter fått støy.
- Varselet lages i `fullstendighet`, som allerede eier funnene med `klausul_id = null`. Ellers ville
  `fullstendighet` slettet det.
