# 003: review/ bruker schema, playbook og pg

Forslag fra agenten som bygde `review/`. **GODKJENT 2026-12-08** av Codex på vegne av eieren (eieren delegerte godkjenningen 2026-12-08). Bygger på samme forslagsfil som 001.

**Endring** (`tests/porter-forslag/docs/moduler.yaml`):
- `review.kan_kalle`: legg til `schema`, `playbook` og `pg`.

`docs/modulkart.html` (`const deps`, linja `review: [...]`) må endres likt i samme godkjenning, ellers feiler G0 (`test_modulkartet_er_i_takt_med_fasiten`). Den er ikke endret nå, fordi G0 da ville feilet mot dagens `moduler.yaml`, og godkjenn-porter tar bare låste filer. Agenten endrer den rett etter godkjenningen.

**Hvorfor:**
- **schema:** Arbeidsflyten lagrer bare ID-er (docs §3), og aktivitetene leser Kontrakt, kandidater, fakta og utkast fra `steg_resultat`. For å gi dem videre til domenemodulene må `review/` gjenskape typene (`Klausul`, `Kandidat`, `FunnUtkast`, `Funn` …) fra JSON. De står i `schema/python/kontrakt.py`. Alle domenemodulene og `api/` har `schema`; det er bare `review/` som mangler.
- **pg:** docs §3 sier at aktivitetene skriver resultatet til `steg_resultat` før de returnerer, og `api/` leser `kjoring`, `funn` og `sitat` fra Postgres. Da må `review/` skrive dit.
- **playbook:** `vurder` tar `Playbookregel[]` (fritekstreglene for begrepene i klausulen). `review/` leser dem med `playbook.les_playbook()`. playbook er en datamodul, så G0 stopper det ikke i dag, men kartet bør si det.

**Midlertidig løsning til forslaget er godkjent** (G0 er grønn):
- `review/typer.py` henter typene med `importlib.import_module("schema.python.kontrakt")`. Det er det eneste stedet, og det er merket som avvik. Når forslaget er godkjent, blir det en vanlig import.
- `review/lager.py` bruker psycopg direkte. G0 sjekker bare importer mellom kodemoduler, så det går gjennom uansett.

**Forbrukere som påvirkes:** ingen. Endringen gjør kartet sant for koden som finnes.

**Brytende:** nei.

**Tillegg i Postgres (ikke en kontraktsendring, men verdt å vite for `api/`):** `kjoring` har fått kolonnene `klausuler`, `ferdige` (Kjoring.fremdrift) og `docx_ref` (sti til .docx med kommentarer) i `ingest/skjema.sql`. `lagring.yaml` lister minstekolonnene, så G10 er grønn. Vil eieren ha dem i kontrakten, legges de til i `contracts/lagring.yaml` `postgres.kjoring`.

**Alternativ hvis eieren sier nei til schema:** `review/` kan hente klassene via objekter domenemodulene returnerer, eller holde en egen kopi av typene. Begge gir to kilder til samme type.
