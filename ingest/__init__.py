"""ingest/: Lovdata → Postgres (fasit), OpenSearch og Neo4j. Offline-steg, kjøres med `make ingest`.

Kontrakten mot lagrene står i contracts/lagring.yaml (port G10). Se ingest/README.md.
"""
from ingest.lovdata import LOVER, lag_ledd_id, lag_paragraf_id, les_lov, lovdata_url, lovtekst

__all__ = ["LOVER", "lag_ledd_id", "lag_paragraf_id", "les_lov", "lovdata_url", "lovtekst"]
