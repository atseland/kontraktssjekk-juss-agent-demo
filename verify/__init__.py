"""verify/: kildekontroll av lovsitater og regelsjekk av fakta. Se verify/README.md."""
from __future__ import annotations

from .drift import lag_drifts_verifier
from .kildekontroll import FalskVerifier, Kildekontroll, lag_verifier
from .kontraktsfakta import kontroller_kontraktsfakta
from .normalisering import normaliser, ordrett
from .regler import LOVREGLER, lovbrudd, playbookbrudd, sjekk_lovregler, sjekk_playbook


def _ingen_ledd(ledd_id: str):
    raise LookupError(ledd_id)


class _AvstarAlltid:
    """Minimal DecisionClient for porttesten G5. Brukes ikke i drift."""

    def stotter(self, ledd, pastand):
        raise AssertionError("skal ikke kalles uten ledd")


KONTRAKT_IMPLEMENTASJONER = {
    "Verifier": [FalskVerifier, lambda: lag_verifier(_AvstarAlltid(), _ingen_ledd)],
}

__all__ = [
    "KONTRAKT_IMPLEMENTASJONER",
    "LOVREGLER",
    "FalskVerifier",
    "Kildekontroll",
    "kontroller_kontraktsfakta",
    "lag_drifts_verifier",
    "lag_verifier",
    "lovbrudd",
    "normaliser",
    "ordrett",
    "playbookbrudd",
    "sjekk_lovregler",
    "sjekk_playbook",
]
