"""Grensesnittet mot arbeidsflyten i review/ (contracts/temporal.yaml, docs/kontrakter.md §3).

api/ importerer ikke review/: workflowen startes med navnet som streng. Input er ett objekt
{kjoring_id, fil_ref, schema_versjon}, workflow-ID = kjoring_id. Signalet advokat_vurdering
sendes med tre posisjonelle argumenter (funn_id, status, kommentar) som i §3.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Protocol

log = logging.getLogger("api.arbeidsflyt")

WORKFLOW = "GjennomgangWorkflow"
QUERY_STATUS = "status"
SIGNAL_VURDERING = "advokat_vurdering"


class ArbeidsflytIkkeFunnet(Exception):
    """Workflowen finnes ikke eller er avsluttet."""


class ArbeidsflytUtilgjengelig(Exception):
    """Temporal svarer ikke, eller kallet feilet av andre grunner."""


class Arbeidsflyt(Protocol):
    async def start(self, kjoring_id: str, fil_ref: str, schema_versjon: str) -> None: ...

    async def status(self, kjoring_id: str) -> dict | None:
        """Svaret på query `status` (Kjoring som dict), eller None hvis det ikke kan hentes."""

    async def send_vurdering(self, kjoring_id: str, funn_id: str, status: str, kommentar: str | None) -> None:
        """Kaster ArbeidsflytIkkeFunnet eller ArbeidsflytUtilgjengelig."""


class TemporalArbeidsflyt:
    """Ekte klient. Kobler til Temporal ved første bruk, ikke ved import."""

    def __init__(self, adresse: str, navnerom: str, koe: str, query_tidsavbrudd_s: float = 2.0):
        self.adresse, self.navnerom, self.koe = adresse, navnerom, koe
        self._query_tid = timedelta(seconds=query_tidsavbrudd_s)
        self._klient = None
        self._laas = asyncio.Lock()

    async def _hent_klient(self):
        async with self._laas:
            if self._klient is None:
                from temporalio.client import Client
                from temporalio.contrib.pydantic import pydantic_data_converter

                try:
                    self._klient = await Client.connect(self.adresse, namespace=self.navnerom,
                                                        data_converter=pydantic_data_converter)
                except Exception as e:
                    raise ArbeidsflytUtilgjengelig(f"Får ikke kontakt med Temporal på {self.adresse}: {e}") from e
        return self._klient

    async def start(self, kjoring_id: str, fil_ref: str, schema_versjon: str) -> None:
        from temporalio.common import WorkflowIDReusePolicy

        klient = await self._hent_klient()
        try:
            await klient.start_workflow(
                WORKFLOW, {"kjoring_id": kjoring_id, "fil_ref": fil_ref, "schema_versjon": schema_versjon},
                id=kjoring_id, task_queue=self.koe,
                id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE)
        except Exception as e:
            log.exception("Kunne ikke starte %s for %s", WORKFLOW, kjoring_id)
            raise ArbeidsflytUtilgjengelig(f"Kunne ikke starte arbeidsflyten: {e}") from e

    async def status(self, kjoring_id: str) -> dict | None:
        try:
            klient = await self._hent_klient()
            svar = await klient.get_workflow_handle(kjoring_id).query(
                QUERY_STATUS, result_type=dict, rpc_timeout=self._query_tid)
        except Exception as e:  # noqa: BLE001
            # Fremdrift er pynt: Postgres er fasit for status, så kjøringen vises likevel.
            log.warning("Query %s mot %s feilet: %s", QUERY_STATUS, kjoring_id, e)
            return None
        return svar if isinstance(svar, dict) else None

    async def send_vurdering(self, kjoring_id: str, funn_id: str, status: str, kommentar: str | None) -> None:
        from temporalio.service import RPCError, RPCStatusCode

        klient = await self._hent_klient()
        try:
            await klient.get_workflow_handle(kjoring_id).signal(SIGNAL_VURDERING, args=[funn_id, status, kommentar])
        except RPCError as e:
            if e.status == RPCStatusCode.NOT_FOUND:
                raise ArbeidsflytIkkeFunnet(str(e)) from e
            raise ArbeidsflytUtilgjengelig(str(e)) from e
        except Exception as e:
            raise ArbeidsflytUtilgjengelig(str(e)) from e


class FalskArbeidsflyt:
    """Testfake: husker kall og svarer med faste verdier."""

    def __init__(self, status: dict | None = None, feil_ved_start: Exception | None = None,
                 feil_ved_signal: Exception | None = None):
        self.startet: list[dict] = []
        self.signaler: list[dict] = []
        self.statussvar = status
        self.feil_ved_start = feil_ved_start
        self.feil_ved_signal = feil_ved_signal

    async def start(self, kjoring_id: str, fil_ref: str, schema_versjon: str) -> None:
        if self.feil_ved_start:
            raise self.feil_ved_start
        self.startet.append({"kjoring_id": kjoring_id, "fil_ref": fil_ref, "schema_versjon": schema_versjon})

    async def status(self, kjoring_id: str) -> dict | None:
        return self.statussvar

    async def send_vurdering(self, kjoring_id: str, funn_id: str, status: str, kommentar: str | None) -> None:
        if self.feil_ved_signal:
            raise self.feil_ved_signal
        self.signaler.append({"kjoring_id": kjoring_id, "funn_id": funn_id, "status": status,
                              "kommentar": kommentar})
