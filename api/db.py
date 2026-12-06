"""Postgres-tilgang for api/ (psycopg 3, asynkron pool).

Poolen åpnes i app-ens lifespan, ikke ved import. Tabellene eies av ingest/skjema.sql.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


class Database:
    def __init__(self, url: str, min_size: int = 1, max_size: int = 10):
        self.url = url
        self._pool: AsyncConnectionPool | None = None
        self._min, self._max = min_size, max_size

    async def aapne(self) -> None:
        if self._pool is None:
            self._pool = AsyncConnectionPool(self.url, min_size=self._min, max_size=self._max, open=False,
                                             kwargs={"row_factory": dict_row})
            await self._pool.open()

    async def lukk(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    @asynccontextmanager
    async def forbindelse(self) -> AsyncIterator[AsyncConnection]:
        """Én forbindelse i én transaksjon: commit ved normal slutt, rollback ved unntak."""
        if self._pool is None:
            await self.aapne()
        async with self._pool.connection() as conn:
            yield conn
