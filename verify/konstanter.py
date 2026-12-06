"""Tall fra utenfor lovteksten som reglene trenger. Én kilde per tall."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Grunnbelop:
    kr: float
    gjelder_fra: date
    kilde: str


# Grunnbeløpet i folketrygden (G). Oppdateres hvert år 1. mai.
# Loven knytter G til et tidspunkt (§ 12: avtaletida, § 18: da forsinkelsen oppstod).
# PoC-en bruker gjeldende G for alle kontrakter. Det er en forenkling.
GRUNNBELOP = Grunnbelop(
    kr=136_549,
    gjelder_fra=date(2026, 5, 1),
    kilde="NAV, https://g.nav.no/api/v1/grunnbeloep (hentet 2026-12-06)",
)

BUOFL = "LOV-1997-06-13-43"
