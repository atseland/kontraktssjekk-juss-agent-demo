"""G5 review → domenemodulene. Typer A og C (protokoll-samsvar).

Krav til implementasjonen: hver modul i contracts/protocols.py EIERE eksporterer
    KONTRAKT_IMPLEMENTASJONER = {"<Protocol>": [fabrikk, …]}
der hver fabrikk kan kalles uten argumenter, og minst én lager en testfake (klassenavn
starter på "Falsk"). Hver implementasjon består isinstance() og har samme parameternavn
i samme rekkefølge som protokollen.
"""
import pytest

from _hjelp import attr_eller_xfail, mangler, modul_eller_xfail, parameternavn, protokoll_metoder, protokoller

P = protokoller()


@pytest.mark.parametrize("protokoll", sorted(P.EIERE))
def test_implementasjonene_folger_protokollen(protokoll):
    modul = P.EIERE[protokoll]
    impl = attr_eller_xfail(modul_eller_xfail(modul), "KONTRAKT_IMPLEMENTASJONER")
    fabrikker = impl.get(protokoll) or mangler(f"{modul}: KONTRAKT_IMPLEMENTASJONER[{protokoll!r}]", modul)
    proto = getattr(P, protokoll)
    objekter = [f() for f in fabrikker]
    assert any(type(o).__name__.startswith("Falsk") for o in objekter), (
        f"{modul}: {protokoll} mangler en testfake (klassenavn som starter på 'Falsk')"
    )
    for o in objekter:
        navn = type(o).__name__
        assert isinstance(o, proto), f"{navn} består ikke isinstance(…, {protokoll})"
        for metode in protokoll_metoder(proto):
            assert parameternavn(getattr(o, metode)) == parameternavn(getattr(proto, metode)), (
                f"{navn}.{metode}: parameterne skal være {parameternavn(getattr(proto, metode))}"
            )
