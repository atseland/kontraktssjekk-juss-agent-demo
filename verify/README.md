# verify/

Kildekontroll av lovsitater og regelsjekk av fakta. Implementerer `Verifier` i `contracts/protocols.py` (port G5 og G11).

```python
from verify import lag_verifier, lovbrudd, playbookbrudd
v = lag_verifier(beslutning, ledd)          # DecisionClient, ledd(ledd_id) -> Ledd
v.verifiser(sitat, pastand)                  # -> Verifisering
brudd = v.sjekk_regler(fakta, "kj:Dagmulkt") # -> Regelbrudd[] (R-… og P-…)
lovbrudd(brudd)       # R-…: review/ gir STRIDER_MOT_LOV
playbookbrudd(brudd)  # P-…: review/ gir AVVIK_PLAYBOOK
```

`lag_drifts_verifier(ledd)` (`drift.py`) lager den ekte verifieren med `decision.JevKlient`. Den finnes for `api/` (`POST /verifiser`), som ikke kan kalle `decision/` selv. Forslag fra agenten som bygde `api/`.

## Kildekontroll (`kildekontroll.py`, `normalisering.py`)

- `ordrett`: sitatet er en delstreng av `ledd.tekst` etter normalisering: NFKC, små bokstaver, ett mellomrom, uten anførselstegn, alle bindestreker og tankestreker som `-`, uten mellomrom foran skilletegn (Lovdata-uttrekket har «§§ 10 og 11 ,»), og uten skilletegn i start og slutt av sitatet. Utelatelser («…», «[…]») inne i sitatet støttes ikke og gir uverifisert.
- `verifisert` krever `ordrett` og at `beslutning.stotter(ledd, pastand)` gir `valgt is True` og `utfall == "godta"`. Alt annet er uverifisert.
- Står sitatet ikke ordrett, eller finnes ikke leddet (`ledd()` kaster `LookupError` eller gir `None`), spørres ikke Jev. `stotter` blir da en `Beslutning` med `modell = "verify:ikke-spurt"` og `utfall = "avsta"`. Det sparer et kall som ikke kan endre utfallet.

## Regler (`regler.py`)

Valgene i denne fila (Python-tabell i stedet for SHACL, prinsippet for manglende fakta, gjeldende G, og at Jev ikke spørres ved tekstbom) er forslag fra agenten som bygde modulen, ikke eierens beslutninger.

**Valg: Python-regler i en tabell, ikke SHACL.** Kontrakten sier at SHACL-regler sjekker faktaene. Reglene trenger likevel logikk som SHACL bare kan uttrykke med SPARQL: grenser som avhenger av et annet felt (rett til grunn), G fra en konstant, og «uavgjort» når et faktum mangler. En tabell med én funksjon per regel er kortere, lett å teste og gir sporbar `regel_id`, `felt`, `verdi`, `krav` og `ledd_id`. Typene er allerede sjekket av Pydantic (Fakta-klassene i `schema/python/fakta.py`), så den genererte `schema/shacl/fakta.shacl.ttl` brukes ikke her.

**Manglende fakta:** en regel gir bare brudd når verdien bryter loven uansett hva de manglende faktaene er. Et falskt lovbrudd er dyrere enn et tapt, fordi `review/` da hopper over Jev.
- Rett til grunn ukjent: den laveste grensen loven har brukes (0,75 promille i § 18, 3 % i § 12).
- Vederlag ukjent: garantireglene (§ 12) gir ikke brudd, fordi unntaket for vederlag til og med 2 G ikke kan utelukkes. De slår til bare når `vederlag_kr` er hentet ut.

**G** står i `konstanter.py` med dato og kilde (136 549 kr fra 2026-05-01, NAV). Loven knytter G til avtaletida (§ 12) og til når forsinkelsen oppsto (§ 18). PoC-en bruker gjeldende G.

| regel_id | Felt | Krav | Ledd |
|---|---|---|---|
| R-DM-01 | `sats_promille` | minst 1 ‰ (0,75 ‰ ved rett til grunn) | § 18 (2) |
| R-DM-02 | `grunnlag` | minstesats regnet av bare en del av vederlaget er under loven | § 18 (2) |
| R-DM-03 | `fast_belop_kr` | minst 0,5 % av G per dag | § 18 (2) |
| R-DM-04 | `fast_belop_kr` | minst 1 ‰ (0,75 ‰) av `vederlag_kr` per dag | § 18 (2) |
| R-DM-05 | `maks_dager` | tak på minst 100 dager | § 18 (2) |
| R-GA-01 | `prosent_for_overtakelse` | minst 10 % (3 % ved rett til grunn), når vederlag > 2 G | § 12 (3)/(4) |
| R-GA-02 | `prosent_etter_overtakelse` | minst 5 %, når vederlag > 2 G | § 12 (3)/(4) |
| R-GA-03 | `ar_etter_overtakelse` | minst 5 år, når vederlag > 2 G | § 12 (3)/(4) |
| R-FO-01 | `prosent_etter_overtakelse` | minst 10 % betales ikke før overtakelse | § 47 (1) c |
| R-OT-01 | `varsel_dager` | minst 7 dagers varsel til overtakelsesforretning | § 15 (1) |
| R-MA-01 | `reklamasjonsfrist_ar` | absolutt frist minst 5 år | § 30 (1) |
| R-EN-01 | `grense_prosent` | endringsretten kan bare avgrenses ved 15 % eller mer | § 9 (3) |

**Med vilje ikke med:**
- § 41 (3), prisoverslag inntil 15 %: gjelder ikke når en annen grense er uttrykkelig avtalt, så en avtalt prosent er ikke et sikkert lovbrudd. Byråets grense ligger i playbooken.
- § 54, avbestillingsgebyr: loven har ikke noe tall, bare «rimeleg». Ligger i playbooken.
- § 47 (3): garanti for forskudd fritar bare fra bokstav a og b, så R-FO-01 gjelder uansett `sikkerhet_for_forskudd`.
- Ja/nei-krav uten tall (§ 41 (6) skriftlig prisstigning, § 52 avbestillingsrett, § 15 (3) nekte overtakelse): vurderes av Jev.

## Playbook

`sjekk_regler` sjekker også maskinelle betingelser i `playbook/` (`P-…`). Betingelsen sier hva som skal holde. Mangler feltet, gir regelen ikke brudd. `ledd_id` i bruddet er regelens `forankret_i`. Playbooken leses med `playbook.les_playbook()`; se `docs/kontraktsendringer/001-…` om avhengigheten.

## Tester

`uv run pytest tests/verify` og `make test-porter` (G5, G11).
