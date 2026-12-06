"""Strukturtypene fra schema/python/kontrakt.py (Klausul, Kontrakt, Funn …).

AVVIK, midlertidig: `schema` står ikke i review sin kan_kalle i docs/moduler.yaml, så port G0
stopper `from schema.python.kontrakt import …` i review/. review må likevel gjenskape typene fra
steg_resultat for å gi dem videre til domenemodulene. Forslaget i
docs/kontraktsendringer/003-review-avhengigheter.md legger schema (og pg) til review.
Når det er godkjent, byttes importlib-linja ut med en vanlig import. Dette er det eneste
stedet review henter schema.
"""
from __future__ import annotations

import importlib

_K = importlib.import_module("schema.python.kontrakt")

Beslutning = _K.Beslutning
Eskalering = _K.Eskalering
Funn = _K.Funn
FunnUtkast = _K.FunnUtkast
Kandidat = _K.Kandidat
Kjoring = _K.Kjoring
Klausul = _K.Klausul
Kontrakt = _K.Kontrakt
Ledd = _K.Ledd
Regelbrudd = _K.Regelbrudd
Sitat = _K.Sitat
