"""Verifier: kildekontroll av sitater og regelsjekk av fakta (contracts/protocols.py)."""
from __future__ import annotations

from collections.abc import Callable, Iterable

from schema.python.kontrakt import Beslutning, Ledd, Playbookregel, Regelbrudd, Sitat, Verifisering

from .normalisering import ordrett
from .regler import sjekk_lovregler, sjekk_playbook

IKKE_SPURT = "verify:ikke-spurt"


def _felt(obj, navn):
    v = obj.get(navn) if isinstance(obj, dict) else getattr(obj, navn, None)
    return getattr(v, "value", v)


def _ikke_spurt() -> Beslutning:
    """Jev spørres ikke når sitatet ikke står ordrett eller leddet ikke finnes: svaret ville ikke endre utfallet."""
    return Beslutning(type="STOTTER_PASTAND", valgt=None, konfidens=0.0, utfall="avsta",
                      terskel=0.0, modell=IKKE_SPURT)


class Kildekontroll:
    """Den ekte Verifier-en. Sett sammen med lag_verifier(beslutning, ledd)."""

    def __init__(self, beslutning, ledd: Callable[[str], Ledd],
                 playbookregler: Iterable[Playbookregel] | None = None):
        self._beslutning = beslutning
        self._ledd = ledd
        self._playbook = playbookregler

    def _playbookregler(self) -> list[Playbookregel]:
        if self._playbook is None:
            from playbook import les_playbook
            self._playbook = les_playbook()
        return list(self._playbook)

    def sjekk_regler(self, fakta, begrep: str) -> list[Regelbrudd]:
        """Lovbrudd (R-…) først, så playbookbrudd (P-…). Skill dem med regler.lovbrudd/playbookbrudd."""
        return sjekk_lovregler(fakta, begrep) + sjekk_playbook(fakta, begrep, self._playbookregler())

    def verifiser(self, sitat, pastand: str) -> Verifisering:
        if isinstance(sitat, dict):
            sitat = Sitat.model_validate(sitat)
        try:
            ledd = self._ledd(sitat.ledd_id)
        except LookupError:
            ledd = None
        if ledd is None:
            return Verifisering(ordrett=False, stotter=_ikke_spurt(), status="uverifisert")
        if isinstance(ledd, dict):
            ledd = Ledd.model_validate(ledd)
        if not ordrett(sitat.tekst, ledd.tekst):
            return Verifisering(ordrett=False, stotter=_ikke_spurt(), status="uverifisert")
        stotter = self._beslutning.stotter(ledd, pastand)
        if isinstance(stotter, dict):
            stotter = Beslutning.model_validate(stotter)
        ok = _felt(stotter, "valgt") is True and _felt(stotter, "utfall") == "godta"
        return Verifisering(ordrett=True, stotter=stotter, status="verifisert" if ok else "uverifisert")


def lag_verifier(beslutning, ledd):
    """beslutning: DecisionClient. ledd(ledd_id) -> Ledd slår opp lovteksten (Postgres i drift)."""
    return Kildekontroll(beslutning, ledd)


class FalskVerifier:
    """Testfake for review/: gir faste svar uten Jev og uten lovtekst."""

    def __init__(self, regelbrudd: list[Regelbrudd] | None = None, status: str = "verifisert"):
        self.regelbrudd = list(regelbrudd or [])
        self.status = status

    def sjekk_regler(self, fakta, begrep: str) -> list[Regelbrudd]:
        return [b for b in self.regelbrudd if b.begrep == begrep]

    def verifiser(self, sitat, pastand: str) -> Verifisering:
        return Verifisering(ordrett=self.status == "verifisert", status=self.status,
                            stotter=Beslutning(type="STOTTER_PASTAND", valgt=self.status == "verifisert",
                                               konfidens=1.0, utfall="godta", terskel=0.0, modell="falsk"))
