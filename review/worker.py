"""Temporal-worker for GjennomgangWorkflow med de ekte modulene.

    uv run python -m review.worker

Adresser fra config (tjenester.temporal_adresse, temporal_koe, postgres_url, opensearch_url).
Opper-nøkkelen hentes av decision/ og llm/ selv via config ved første kall.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import logging

from config import innstillinger
from review.aktiviteter import AKTIVITETER
from review.arbeidsflyt import GjennomgangWorkflow
from review.avhengigheter import Avhengigheter, sett_avhengigheter
from review.lager import PgLager, PgSvarcache

log = logging.getLogger("review.worker")
MAKS_AKTIVITETER = 16


def lag_retriever(lager: PgLager):
    """Den ekte Retrieveren fra retrieval/ hvis den finnes, ellers den midlertidige BM25-varianten."""
    import retrieval

    for navn in ("lag_standard_retriever", "lag_ekte_retriever", "standard_retriever"):
        fabrikk = getattr(retrieval, navn, None)
        if callable(fabrikk):
            log.info("Bruker retrieval.%s()", navn)
            return fabrikk()
    from review.midlertidig_retriever import MidlertidigBM25Retriever

    log.warning("retrieval/ har ingen ferdig Retriever: bruker MIDLERTIDIG BM25-retriever (uten kNN, graf og rerank)")
    return MidlertidigBM25Retriever(innstillinger()["tjenester"]["opensearch_url"], lager)


def lag_ekte_avhengigheter(lager: PgLager) -> Avhengigheter:
    from decision import IngenCache, JevKlient, last_begreper, les_terskler
    from llm import IngenCache as LLMIngenCache
    from llm import lag_opper_klient
    from output import KommentarSkriver
    from parse import KontraktParser
    from playbook import les_playbook
    from verify import lag_verifier

    oppsett = innstillinger()
    cache_paa = oppsett.get("budsjett", {}).get("cache", True)
    dcache = PgSvarcache(lager, "decision") if cache_paa else IngenCache()
    lcache = PgSvarcache(lager, "llm") if cache_paa else LLMIngenCache()
    begreper = last_begreper()
    terskler = les_terskler()
    return Avhengigheter(
        parser=KontraktParser(),
        retriever=lag_retriever(lager),
        beslutning=lambda: JevKlient(cache=dcache, begreper=begreper, terskler=terskler),
        llm=lambda: lag_opper_klient(cache=lcache),
        verifier=lag_verifier,
        skriver=KommentarSkriver(),
        lager=lager,
        begreper=lambda: begreper,
        playbook=les_playbook,
        budsjett_usd=float(oppsett["budsjett"]["maks_usd_per_kjoring"]),
    )


async def koble_til():
    from temporalio.client import Client

    t = innstillinger()["tjenester"]
    return await Client.connect(t["temporal_adresse"], namespace=t["temporal_navnerom"])


def lag_worker(klient, pool: concurrent.futures.Executor):
    from temporalio.worker import Worker

    return Worker(klient, task_queue=innstillinger()["tjenester"]["temporal_koe"], workflows=[GjennomgangWorkflow],
                  activities=list(AKTIVITETER.values()), activity_executor=pool,
                  max_concurrent_activities=MAKS_AKTIVITETER)


def start_avhengigheter() -> PgLager:
    lager = PgLager(innstillinger()["tjenester"]["postgres_url"])
    sett_avhengigheter(lag_ekte_avhengigheter(lager))
    return lager


async def main() -> None:
    start_avhengigheter()
    klient = await koble_til()
    with concurrent.futures.ThreadPoolExecutor(MAKS_AKTIVITETER) as pool:
        log.info("Worker startet på kø %s", innstillinger()["tjenester"]["temporal_koe"])
        await lag_worker(klient, pool).run()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())
