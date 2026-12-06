"""output/: kontrakten som .docx med Word-kommentarer for funnene. Se output/README.md."""
from output.skriver import FalskOutputWriter, KommentarSkriver

KONTRAKT_IMPLEMENTASJONER = {"OutputWriter": [KommentarSkriver, FalskOutputWriter]}

__all__ = ["KONTRAKT_IMPLEMENTASJONER", "FalskOutputWriter", "KommentarSkriver"]
