"""Meta-port: porttestene og låsen kan ikke endres uten eierens godkjenning.

Før låsen er slått på første gang (`scripts/godkjenn-porter --laas-paa`) finnes verken LAAS eller
referansen utenfor repoet, og da hoppes disse testene over. Finnes én av dem,
gjelder låsen fullt ut: å slette LAAS gir feil så lenge referansen finnes.
"""
import pytest

from _laas import ESKALERING, GODKJENT, LAAS, REFERANSE, avvik, les_laas, les_referanse, sha256

pytestmark = pytest.mark.skipif(
    not LAAS.exists() and not REFERANSE.exists(),
    reason="Låsen er ikke slått på ennå (oppsettfase). Slås på med `scripts/godkjenn-porter --laas-paa`.",
)


def test_laasen_finnes():
    assert LAAS.is_file(), (
        "Porttestene er ikke låst ennå (tests/porter/LAAS mangler).\n" + ESKALERING
    )


def test_laasen_matcher_eierens_referanse():
    ref = les_referanse()
    assert ref, (
        f"Fant ingen godkjent referanse i {REFERANSE}.\n" + ESKALERING
    )
    assert LAAS.is_file() and sha256(LAAS) == ref, (
        "tests/porter/LAAS er endret uten godkjenning.\n" + ESKALERING
    )


def test_ingen_laaste_filer_er_endret():
    a = avvik()
    beskrivelse = "\n".join(
        f"  {art}: {sti}" for art, stier in a.items() for sti in stier
    )
    assert not any(a.values()), (
        f"Låste filer avviker fra LAAS:\n{beskrivelse}\n\n" + ESKALERING
    )


def test_godkjent_kopi_matcher_laasen():
    """Kopien diffen vises mot, skal være nøyaktig det som ble godkjent."""
    assert GODKJENT.is_dir(), f"Fant ikke kopien av godkjent innhold i {GODKJENT}.\n" + ESKALERING
    kopi = {p.relative_to(GODKJENT).as_posix(): sha256(p) for p in GODKJENT.rglob("*") if p.is_file()}
    assert kopi == les_laas(), "Kopien av godkjent innhold stemmer ikke med LAAS.\n" + ESKALERING
