#!/usr/bin/env python3
"""Lab 10 -- load GET /policies/{id}/summary and report the latency percentiles.  PROVIDED.

    python labs/lab10/load_summary.py                                  # your container on 18002, 8 clients, 10 s
    python labs/lab10/load_summary.py --url http://host.docker.internal:18002 --concurrency 1

Closed loop, as in Lab 9's load.py: each client sends a request, waits for the
answer, sends the next. The brief's target is p95 under 50 ms.
"""
from __future__ import annotations

import argparse
import asyncio
import time
from pathlib import Path

import httpx
import pandas as pd

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())


async def run(url: str, conc: int, secs: float) -> None:
    pids = sorted(pd.read_parquet(ROOT / "data/claims/claims.parquet").policy_id.unique())[:2000]
    lat: list[float] = []
    errors = 0
    async with httpx.AsyncClient(base_url=url, timeout=10) as client:
        stop = time.perf_counter() + secs

        async def worker(k: int) -> None:
            nonlocal errors
            i = k
            while time.perf_counter() < stop:
                t0 = time.perf_counter()
                r = await client.get(f"/policies/{pids[i % len(pids)]}/summary")
                i += conc
                if r.status_code == 200:
                    lat.append((time.perf_counter() - t0) * 1000)
                else:
                    errors += 1

        t0 = time.perf_counter()
        await asyncio.gather(*(worker(k) for k in range(conc)))
        wall = time.perf_counter() - t0
    if not lat:
        print(f"no successful requests; {errors} errors -- is the service up at {url}?")
        return
    lat.sort()
    q = lambda p: lat[int(p * (len(lat) - 1))]  # noqa: E731
    print(f"concurrency={conc}  requests_per_s={len(lat) / wall:.0f}  p50_ms={q(.5):.1f}  "
          f"p95_ms={q(.95):.1f}  p99_ms={q(.99):.1f}  errors={errors}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://host.docker.internal:18002")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=10)
    a = ap.parse_args()
    asyncio.run(run(a.url, a.concurrency, a.seconds))


if __name__ == "__main__":
    main()
