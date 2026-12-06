# playbook/

Byråets standpunkter utover loven, i `regler.yaml` (format: `docs/kontrakter.md` §7).

**Reglene som ligger her nå, er forslag laget av en agent, ikke byråets faktiske standpunkter.** Eieren eller en jurist må gå gjennom dem.

```python
from playbook import les_playbook
regler = les_playbook()   # list[Playbookregel], validert og bufret
```

- `betingelse {felt, operator, verdi}` sier hva som skal holde. `verify/` sjekker den og gir `Regelbrudd` med `regel_id` `P-…`, som `review/` gjør til `AVVIK_PLAYBOOK`.
- `instruksjon` er fritekst som `decision/` gir Jev i `vurder`.
- Ukjent begrep, ukjent felt for begrepets Fakta-klasse, verdi av feil type, like id-er, eller både/ingen av `betingelse` og `instruksjon` gir `PlaybookFeil` og stopper innlesingen.
- Begreper og felt kommer fra ontologien via de genererte typene i `schema/python`.
