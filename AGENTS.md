# Regler for agenter i dette repoet

Les [README.md](README.md), [contracts/](contracts/README.md), [docs/kontrakter.md](docs/kontrakter.md) og [docs/moduler.yaml](docs/moduler.yaml) før du endrer kode. `contracts/` er fasit; `docs/kontrakter.md` forklarer.

## Porttester er låst

`contracts/`, `tests/porter/`, `docs/moduler.yaml`, `.githooks/`, `scripts/godkjenn-porter` og `.claude/settings.json` er låst. Bare eieren kan endre dem.

- **Ikke prøv å endre, flytte, slette eller omgå dem.** Det gjelder også `--no-verify`, `chflags`, `sudo` og endring av `core.hooksPath`.
- **Feiler en porttest, er det implementasjonen som skal rettes**, ikke testen.
- **Mener du at en kontrakt må endres:**
  1. Legg den foreslåtte nye versjonen av fila i `tests/porter-forslag/<samme sti som i repoet>`. Eksempel: `tests/porter-forslag/docs/moduler.yaml`.
  2. Skriv `docs/kontraktsendringer/NNN-tittel.md` med hva som endres, hvorfor, hvilke forbrukere som påvirkes, og om endringen er brytende.
  3. Stopp og be eieren kjøre `scripts/godkjenn-porter`.

Kjør `make test-porter` for å sjekke portene. En test merket xfail «ikke implementert» venter på modulen din: docstringen øverst i testfila sier hva modulen må eksportere. Når den finnes, må testen bestå.

Når en modul eller generert fil er ferdig, foreslå den ført inn i `tests/porter/implementert.yaml` (via `tests/porter-forslag/tests/porter/implementert.yaml`). Etter det gir alt som mangler vanlig feil, ikke xfail. De samme testene kjører i git-hookene før commit, merge og push.

## Avhengigheter

En modul kan bare kalle modulene som står under `kan_kalle` i `docs/moduler.yaml`. Port G0 sjekker dette.
