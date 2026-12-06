# Kilder

Kildemateriale som syntetiske kontrakter genereres fra. Hver kilde står i [kilder.yaml](kilder.yaml), med URL, lisens og hva den brukes til. Selve filene ligger ikke i git. Hent dem med:

```sh
uv run scripts/hent-kilder
```

Da lages disse mappene:

- `original/` holder de nedlastede filene.
- `tekst/` holder tekstuttrekk av dem.
- `lov/` holder buofl og håndverkertjenesteloven fra Lovdatas åpne datasett (NLOD 2.0), med ett ledd per linje: `§ 18 (2) …`.

To kilder har ingen URL og må legges i `original/` for hånd: `se_hantverkarformularet17` og `no_sparebank1_bygge_bolig`.

## Regler for bruk

- **`standard-norge` og `opphavsrett`:** les for å lære struktur, tema og typiske tall. Generatoren får ikke kopiere tekst ordrett, og `scripts/generer-kontrakter` sjekker overlapp mot disse kildene.
- **`cc-by-4.0` og `nlod`:** kan gjenbrukes, også ordrett, med kildeangivelse.
- **Ekte kontrakter** (`bruk: ekte`): brukes bare lokalt som testinput for `parse/`. De skal ikke inn i git eller i eval-settet.
