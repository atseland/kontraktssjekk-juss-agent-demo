"""Start én gjennomgang direkte mot Temporal (uten api/) og skriv ut funnene.

    uv run python -m review.kjor samples/contracts/U4-mindre-arbeid-under-2G.docx
    uv run python -m review.kjor <fil> --med-worker          # kjør workeren i samme prosess
    uv run python -m review.kjor <fil> --med-worker --godkjenn-alle --historikk review/historikk/u4.json

Fila kopieres til .data/filer/<kjoring_id>/<filnavn> (fil_ref). Når kjøringen står i venter_vurdering
eller ferdig, skrives funnene ut fra Postgres. --godkjenn-alle sender advokat_vurdering «godkjent» for
hvert uverifiserte funn, så workflowen blir ferdig (brukes for å eksportere en hel historikk).
"""
from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
import contextlib
import logging
import shutil
import time
from pathlib import Path

from ulid import ULID

from config import innstillinger
from review.arbeidsflyt import GjennomgangWorkflow
from review.lager import PgLager
from review.modeller import GjennomgangInput
from review.worker import MAKS_AKTIVITETER, koble_til, lag_worker, start_avhengigheter

ROT = Path(__file__).resolve().parents[1]
SCHEMA_VERSJON = "1.0.0"
SLUTT = ("venter_vurdering", "ferdig", "feilet")


def _skriv_funn(lager: PgLager, kid: str) -> None:
    funn = lager.hent_funn(kid)
    print(f"\n{len(funn)} funn:")
    for f in funn:
        nr = f["klausul_id"].rsplit("/", 1)[-1] if f["klausul_id"] else "(mangler)"
        print(f"\n[{nr}] {f['vurdering']} · {f['begrep']} · {f['alvorlighet']} · {f['avgjort_av']} · {f['status']}")
        print(f"  {f['begrunnelse']}")
        if f.get("forslag_tekst"):
            print(f"  Forslag: {f['forslag_tekst']}")
        for s in f["sitater"]:
            print(f"  - {s['ledd_id']} ({s['status']}): «{s['tekst'][:160]}»")


async def kjor(fil: Path, med_worker: bool, godkjenn_alle: bool, historikk: Path | None) -> None:
    kid = str(ULID())
    mappe = ROT / ".data" / "filer" / kid
    mappe.mkdir(parents=True, exist_ok=True)
    shutil.copy(fil, mappe / fil.name)
    fil_ref = str((mappe / fil.name).relative_to(ROT))

    lager = start_avhengigheter() if med_worker else PgLager(innstillinger()["tjenester"]["postgres_url"])
    klient = await koble_til()
    async with contextlib.AsyncExitStack() as stakk:
        if med_worker:
            pool = stakk.enter_context(concurrent.futures.ThreadPoolExecutor(MAKS_AKTIVITETER))
            await stakk.enter_async_context(lag_worker(klient, pool))
        start = time.monotonic()
        h = await klient.start_workflow(GjennomgangWorkflow.run, GjennomgangInput(kid, fil_ref, SCHEMA_VERSJON),
                                        id=kid, task_queue=innstillinger()["tjenester"]["temporal_koe"])
        print(f"kjoring_id {kid}")
        forrige = None
        while True:
            s = await h.query(GjennomgangWorkflow.status)
            linje = (f"{s['status']}: {s['fremdrift']['ferdige']}/{s['fremdrift']['klausuler']} klausuler, "
                     f"${s['kostnad_usd']:.4f}")
            if linje != forrige:
                print(f"{time.monotonic() - start:6.1f}s {linje}", flush=True)
                forrige = linje
            if s["status"] in SLUTT:
                break
            await asyncio.sleep(2)
        tid = time.monotonic() - start
        _skriv_funn(lager, kid)
        print(f"\nStatus {s['status']}, {s['fremdrift']['klausuler']} klausuler, kostnad ${s['kostnad_usd']:.4f}, "
              f"tid {tid:.0f} s")
        if s.get("feil"):
            print(f"Feil/merknad: {s['feil']}")
        if godkjenn_alle and s["status"] == "venter_vurdering":
            for f in lager.hent_funn(kid):
                if f["status"] == "uverifisert":
                    await h.signal(GjennomgangWorkflow.advokat_vurdering, args=[f["id"], "godkjent", "kjor --godkjenn-alle"])
            s = await h.result()
            print(f"Etter godkjenning: {s['status']}")
        if historikk:
            if s["status"] == "venter_vurdering":
                print("Merk: workflowen venter fortsatt; historikken blir ufullstendig.")
            historikk.write_text((await h.fetch_history()).to_json(), encoding="utf-8")
            print(f"Historikk skrevet til {historikk}")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("fil", type=Path)
    a.add_argument("--med-worker", action="store_true", help="kjør workeren i samme prosess")
    a.add_argument("--godkjenn-alle", action="store_true", help="godkjenn alle uverifiserte funn til slutt")
    a.add_argument("--historikk", type=Path, help="skriv workflow-historikken som JSON hit")
    arg = a.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(kjor(arg.fil.resolve(), arg.med_worker, arg.godkjenn_alle, arg.historikk))


if __name__ == "__main__":
    main()
