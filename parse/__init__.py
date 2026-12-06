"""parse/: kontraktfil (.docx/.pdf) → Kontrakt med klausuler. Se parse/README.md."""
from parse.parser import FalskDocumentParser, KontraktParser

KONTRAKT_IMPLEMENTASJONER = {"DocumentParser": [KontraktParser, FalskDocumentParser]}

__all__ = ["KONTRAKT_IMPLEMENTASJONER", "FalskDocumentParser", "KontraktParser"]
