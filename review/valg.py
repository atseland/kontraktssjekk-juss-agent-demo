"""Aktivitetsvalg og idempotensnøkler etter contracts/temporal.yaml. Rene data, trygt i workflow-sandkassen."""
from __future__ import annotations

# Likt contracts/temporal.yaml (port G4 sjekker det). nokkel er nivået aktiviteten gjelder.
AKTIVITETSVALG: dict[str, dict] = {
    "parse_kontrakt":    {"tidsavbrudd_s": 60,  "forsok": 3, "nokkel": "kjoring"},
    "hent_kontraktsfakta": {"tidsavbrudd_s": 120, "forsok": 3, "nokkel": "kjoring"},
    "klassifiser":       {"tidsavbrudd_s": 10,  "forsok": 5, "nokkel": "klausul"},
    "finn_kandidater":   {"tidsavbrudd_s": 20,  "forsok": 3, "nokkel": "klausul"},
    "velg_ledd":         {"tidsavbrudd_s": 10,  "forsok": 5, "nokkel": "klausul"},
    "hent_fakta":        {"tidsavbrudd_s": 60,  "forsok": 3, "nokkel": "klausul_begrep"},
    "sjekk_regler":      {"tidsavbrudd_s": 5,   "forsok": 3, "nokkel": "klausul_begrep"},
    "vurder":            {"tidsavbrudd_s": 10,  "forsok": 5, "nokkel": "klausul"},
    "eskaler":           {"tidsavbrudd_s": 300, "forsok": 2, "nokkel": "klausul"},
    "skriv_funn":        {"tidsavbrudd_s": 120, "forsok": 3, "nokkel": "klausul"},
    "verifiser_sitater": {"tidsavbrudd_s": 20,  "forsok": 3, "nokkel": "klausul"},
    "fullstendighet":    {"tidsavbrudd_s": 30,  "forsok": 3, "nokkel": "kjoring"},
    "skriv_docx":        {"tidsavbrudd_s": 30,  "forsok": 3, "nokkel": "kjoring"},
}


def idempotensnokkel(steg: str, klausul_id: str | None, begrep: str | None) -> str:
    """nokkel i steg_resultat (kjoring_id, steg, nokkel). Nivået står i AKTIVITETSVALG."""
    niva = AKTIVITETSVALG[steg]["nokkel"]
    if niva == "kjoring":
        return "kjoring"
    if not klausul_id:
        raise ValueError(f"{steg} gjelder en klausul, men klausul_id mangler")
    if niva == "klausul":
        return klausul_id
    if not begrep:
        raise ValueError(f"{steg} gjelder klausul og begrep, men begrep mangler")
    return f"{klausul_id}#{begrep}"
