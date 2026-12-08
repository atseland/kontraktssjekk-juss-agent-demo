# 004: Fakta for hele kontrakten, og «utenfor omfang»

Eieren valgte retningen (B5 og B6, 2026-12-08). Utformingen under er agentens forslag og ikke godkjent.
Forslagsfilene legges i `tests/porter-forslag/` først når 001–003 er godkjent, så de bygger på godkjent innhold.

## Problemet

`hent_fakta(klausul, begrep)` ser bare én klausul. Det som står andre steder i kontrakten, vet ingen:

- **Vederlaget** (`vederlag_kr`): garantiplikten etter § 12 gjelder bare over 2 G, så garantireglene R-GA-01–03
  gir aldri brudd. R-DM-03/04 trenger det også når klausulen bare oppgir en sats.
- **Rett til grunn** (`omfatter_rett_til_grunn`, § 1 første ledd bokstav b): avgjør om § 12 (3) eller (4) og
  hvilken dagmulktsats som gjelder.
- **Hva slags arbeid** kontrakten gjelder: en takjobb på et eksisterende hus (U6) hører under
  håndverkertjenesteloven, ikke buofl. Nå vurderes den etter feil lov.

Feltene `vederlag_kr` og `omfatter_rett_til_grunn` finnes allerede i DagmulktFakta og GarantiFakta (ontologien).
Det som mangler, er et steg som henter dem fra hele kontrakten.

**Testet uten nett** (U5 7.2, garanti 3 % etter overtakelse): uten de to feltene gir reglene ingen brudd. Med
`vederlag_kr = 6 500 000` og `omfatter_rett_til_grunn = true` gir R-GA-02 brudd med § 12 (4), som er fasit.
Det er nå Jev som avgjør klausulen, med feil ledd (§ 12 (3)).

Retting av en tidligere påstand: U5 5.3 (dagmulkt av «vederlaget for bygget») blir ikke endret av dette. Den
fanges av R-DM-02 på `grunnlag`, som ikke avhenger av kontraktsfakta.

## Endringen

Låste filer:

- `contracts/protocols.py`
  - `LLMClient.hent_kontraktsfakta(kontrakt: Kontrakt) -> Kontraktsfakta`
  - `Verifier.sjekk_omfang(fakta: Kontraktsfakta) -> list[Regelbrudd]`
- `contracts/temporal.yaml`: to nye aktiviteter rett etter `parse_kontrakt`, begge med `nokkel: kjoring`:
  - `hent_kontraktsfakta` (modul llm, inn `[Kontrakt]`, ut `Kontraktsfakta`, tidsavbrudd 120 s)
  - `sjekk_omfang` (modul verify, inn `[Kontraktsfakta]`, ut `Regelbrudd[]`, tidsavbrudd 5 s)
- `contracts/schema.linkml.yaml` og `contracts/api.openapi.yaml` (må endres likt):
  - `Vurdering`: ny verdi `UTENFOR_OMFANG`
  - `Funntype`: ny verdi `omfang`

Ikke låste filer (gjøres av agenten etter godkjenning):

- `ontology/kontraktsjuss.linkml.yaml`: ny klasse `Kontraktsfakta` med
  - `kontrakt_id`
  - `vederlag_kr`
  - `omfatter_rett_til_grunn`
  - `arbeid`, en enum med verdiene `ny_bolig`, `ombygging_som_nyoppforing`, `arbeid_pa_eksisterende_bolig`, `annet` og `ukjent`
  - `forbruker` (bool)
  - `sitater`: ordrett tekst fra kontrakten per felt, som verify/ sjekker finnes i kontrakten
- `llm/`: én modellkall per kontrakt over hele teksten. Kostnaden er anslått til rundt $0,02 med Haiku. Ikke målt.
- `verify/`: regel R-OM-01 med ledd `§1/1`. Brudd når `arbeid` er `arbeid_pa_eksisterende_bolig` eller `annet`,
  eller når `forbruker` er false. `ukjent` gir ikke brudd.
- `review/`:
  - fyller tomme `vederlag_kr` og `omfatter_rett_til_grunn` i hver Fakta fra Kontraktsfakta før `sjekk_regler`
    (feltene fra klausulen selv vinner)
  - lager funnet om omfang med `klausul_id = null`, som api/ allerede kan vise

`sjekk_regler(fakta, begrep)` og `hent_fakta(klausul, begrep)` beholder signaturene.

## Forbrukere som påvirkes

- **web/ og assistant/:** ikke bygget. De genererte typene får to nye enum-verdier.
- **eval/:** ikke bygget.
- **api/:** viser de nye verdiene uten endring i koden.

## Brytende

Nei for kode som finnes. En klient med uttømmende `switch` på `Vurdering` eller `Funntype` må utvides.

## Spørsmål til eieren

**Q1: Hva skjer når kontrakten er utenfor omfang?**

- Q1a (agentens anbefaling): stopp klausulgjennomgangen når R-OM-01 gir brudd og sitatet er verifisert.
  - Kjøringen gir ett funn, `UTENFOR_OMFANG`, med alvorlighet høy.
  - Kjøringen går til `venter_vurdering`, så advokaten bekrefter.
  - Er sitatet ikke verifisert, eller `arbeid` er `ukjent`: fortsett som vanlig, med et advarselsfunn øverst.
- Q1b: fortsett alltid med hele gjennomgangen, med funnet om omfang øverst.
  - Fordelen er at ingenting skjules hvis omfangsvurderingen er feil.
  - Ulempen er at alle de andre funnene vises etter feil lov og koster penger.
