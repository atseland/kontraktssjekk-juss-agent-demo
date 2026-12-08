# 001: verify/ leser playbook/, og playbook/ validerer mot schema/

Forslag fra agenten som bygde `verify/` og `playbook/`. **GODKJENT 2026-12-08** av Codex på vegne av eieren (eieren delegerte godkjenningen 2026-12-08).

**Endring** (`tests/porter-forslag/docs/moduler.yaml`):
- `verify.kan_kalle`: legg til `playbook`.
- `playbook.kan_kalle`: legg til `schema`.

`docs/modulkart.html` (`const deps`) må endres likt i samme godkjenning, ellers feiler G0 (`test_modulkartet_er_i_takt_med_fasiten`). Den er ikke endret nå, fordi G0 da ville feilet mot dagens `moduler.yaml`, og godkjenn-porter tar bare låste filer. Agenten endrer den rett etter godkjenningen.

**Hvorfor:**
- Oppgaven og `docs/kontrakter.md` §7 sier at maskinelle playbook-betingelser sjekkes i `verify/`. Da må `verify/` lese playbooken. `lag_verifier(beslutning, ledd)` kan ikke ta playbooken som parameter, fordi G11 sjekker parameterlisten.
- §7 sier at playbooken valideres mot et LinkML-skjema og at ukjent begrep eller felt stopper oppstarten. Innlesingsfunksjonen ligger i `playbook/__init__.py`, så `decision/` og `llm/` kan bruke den (de har `playbook` i `kan_kalle`, men ikke `verify`). Den validerer mot `Playbookregel` og Fakta-klassene i `schema/python`, som er generert fra kontrakten og ontologien.

**Forbrukere som påvirkes:** ingen brudd. `decision/` og `llm/` kan kalle `playbook.les_playbook()`.

**Brytende:** nei. G0 sjekker bare importer mellom kodemoduler, og `playbook` er en datamodul, så koden består G0 både før og etter endringen. Endringen gjør kartet sant.

**Alternativ hvis eieren sier nei:** flytt valideringen til en kopi i både `verify/` og `decision/`/`llm/`, eller la `review/` sende playbookbruddene videre. Begge gir to kilder til samme regel.
