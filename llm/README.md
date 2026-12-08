# llm/

Claude-kallene i analyseløypa, via Opper (`/v3/compat/v1/messages`). Implementerer `LLMClient` i [contracts/protocols.py](../contracts/protocols.py); kravene står i [docs/kontrakter.md §4](../docs/kontrakter.md).

| Metode | Rolle (`modeller.*`) | Gir |
|---|---|---|
| `hent_fakta(klausul, begrep)` | `fakta` (Haiku, effort `low`) | Fakta-klassen for begrepet fra `schema/python/fakta.py` |
| `hent_kontraktsfakta(kontrakt)` | modellen til `fakta` (effort `low`) | `Kontraktsfakta` (vederlag, rett til grunn, omfang, sitater) |
| `skriv_funn(klausul, ledd, vurdering, regelbrudd)` | `skriv` (Sonnet, effort `medium`) | `FunnUtkast` |
| `eskaler(klausuler, ledd, sporsmal)` | `eskaler` (nå Sonnet, effort `high`) | `Eskalering` |

```python
from llm import lag_opper_klient
k = lag_opper_klient()            # ekte klient; nøkkelen leses ved første kall
k.hent_fakta(klausul, "kj:Dagmulkt")
k.kostnad_usd, k.kall             # sum og hvert kall (modell, forsøk, cachetreff, kostnad)
```

## Slik virker det

- **Strukturert utdata:** modellen svarer ved å kalle ett verktøy med JSON-skjema (`skjema.py`). Fakta-skjemaet lages fra Pydantic-klassen; alle felt er påkrevd og nullable, så modellen må skrive null for det klausulen ikke sier. `ledd_id` i sitater er en `enum` av leddene modellen fikk.
- **Claude 5.5 via Opper:** `tool_choice: auto` (tvunget verktøyvalg gir 400 på 5.5), `thinking: adaptive` og `output_config.effort`. Svaret kan starte med thinking-blokker; verktøykallet finnes etter type og navn.
- **Validering:** svaret valideres mot Pydantic, og sitatene med `valider_sitater`. Ugyldig svar gir én ny forespørsel med feilen og det forrige svaret i prompten, deretter `UgyldigUtdata`. Sitater som ikke er ordrette (samme normalisering som `verify/`), gir også et nytt forsøk, men slippes gjennom i andre forsøk så `verify/` kan merke dem uverifisert. Avslag (`stop_reason: refusal`) gir `LLMFeil` uten nytt forsøk.
- **Kostnad:** `send` legger `x-opper-cost` fra svarheaderen inn i svaret (`_opper_kostnad_usd`); ellers brukes `usage.cost`.
- **Cache:** på sha256 av modell og hele forespørselen, bare for svar som besto valideringen. `MinneCache` er standard; en Postgres-tabell kobles på ved å implementere `Svarcache` (`hent`, `lagre`). `budsjett.cache: false` slår den av.
- **Prompter:** `prompter.py`, med versjon i `PROMPTVERSJONER` (lagres i `Funn.promptversjon`).
- **HTTP:** `opper.py` er et tynt httpx-lag, ikke Anthropic-SDK-en som docs §10 nevner: SDK-en er ikke en avhengighet, kontrakten krever sømmen `send(sti, kropp)`, og vi trenger svarheaderen med kostnad.

## Begrensninger

- `kj:Frist` og `kj:Ufravikelighet` har ingen Fakta-klasse i ontologien; `hent_fakta` gir `IngenFaktaklasse` (en `ValueError`).
- Ingen Langfuse-sporing og ingen Opper-økt per kjøring ennå (docs §10).

## Test

- `uv run pytest tests/llm`: uten nettverk, med en falsk `send`.
- `uv run python -m llm.royktest --lov <sti til buofl.txt>`: mot ekte Opper, ca. $0.03.
