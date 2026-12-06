"""Fabrikk for den ekte Verifier-en i drift: kildekontroll med Jev (decision.JevKlient).

Finnes så api/ kan bruke kildekontrollen (POST /verifiser) uten å importere decision/, som
api ikke har i `kan_kalle` (docs/moduler.yaml). verify → decision er lov.
Forslag fra agenten som bygde api/, ikke eierens beslutning.
"""
from __future__ import annotations

from collections.abc import Callable
from functools import cache

from .kildekontroll import lag_verifier


@cache
def _jev():
    """Én JevKlient per prosess, så svar-cachen og kostnadstelleren deles."""
    from decision import JevKlient

    return JevKlient()


def lag_drifts_verifier(ledd: Callable):
    """ledd(ledd_id) -> Ledd slår opp lovteksten (kaster LookupError eller gir None når den mangler)."""
    return lag_verifier(_jev(), ledd)
