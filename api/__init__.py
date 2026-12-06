"""api/: REST-API-et (FastAPI) mot web/ og assistant/. Se api/README.md.

    uv run uvicorn api:app --port 8000
"""
from .app import Avhengigheter, lag_app

app = lag_app()

__all__ = ["Avhengigheter", "app", "lag_app"]
