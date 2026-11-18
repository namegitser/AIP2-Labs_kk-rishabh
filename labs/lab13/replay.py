#!/usr/bin/env python3
"""Lab 13 -- replay a year of production through the deployed service.  PROVIDED.

    python labs/lab13/replay.py                           # months 12-23, 15 s per month
    python labs/lab13/replay.py --months 12 13 --seconds-per-month 5
    python labs/lab13/replay.py --seconds-per-month 0     # as fast as it will go

The model was trained on months 0-11. Months 12-23 are the year it spent in
production: every claim, in the order it was filed, sent to POST /predict
through the router (the same door real traffic uses). Pacing makes the
dashboard's time axis read like a calendar: at 15 s per month, a year is 3 minutes.

What this does NOT send: the outcome. Whether a claim should have been rejected
is known weeks later, after review or audit. monitor.py joins it in afterwards,
one month late -- the way labels really arrive.
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "labs/lab11"))
from load import FIELDS  # noqa: E402  -- the v2 payload fields


def month_of_claims(df: pd.DataFrame, m: int) -> list[dict]:
    rows = df[df["month_index"] == m].sort_values(["claim_date", "claim_id"])[FIELDS].copy()
    rows["claim_date"] = rows["claim_date"].dt.date.astype(str)
    return [{k: (v.item() if hasattr(v, "item") else v) for k, v in r.items()}
            for r in rows.to_dict(orient="records")]


async def replay_month(client: httpx.AsyncClient, claims: list[dict], seconds: float,
                       concurrency: int) -> dict:
    sem = asyncio.Semaphore(concurrency)
    lat, errors = [], 0
    t0 = time.perf_counter()
    gap = seconds / len(claims) if seconds > 0 else 0.0

    async def one(i: int, c: dict) -> None:
        nonlocal errors
        wait = t0 + i * gap - time.perf_counter()
        if wait > 0:
            await asyncio.sleep(wait)
        async with sem:
            s = time.perf_counter()
            try:
                r = await client.post("/predict", json=c)
                ok = r.status_code == 200
            except httpx.HTTPError:
                ok = False
            lat.append((time.perf_counter() - s) * 1000)
            errors += not ok

    await asyncio.gather(*(one(i, c) for i, c in enumerate(claims)))
    return {"n": len(claims), "errors": errors, "secs": time.perf_counter() - t0,
            "p50": statistics.median(lat), "p95": float(np.percentile(lat, 95))}


async def main_async(a: argparse.Namespace) -> None:
    df = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    months = a.months or list(range(12, 24))
    print(f"replaying months {months[0]}-{months[-1]} to {a.url}, {a.seconds_per_month} s/month")
    total = {"n": 0, "errors": 0}
    async with httpx.AsyncClient(base_url=a.url, timeout=30) as client:
        for m in months:
            r = await replay_month(client, month_of_claims(df, m), a.seconds_per_month, a.concurrency)
            total["n"] += r["n"]
            total["errors"] += r["errors"]
            print(f"  month {m:>2}: {r['n']:>5} claims in {r['secs']:5.1f}s  errors {r['errors']:<3} "
                  f"p50 {r['p50']:5.1f} ms  p95 {r['p95']:6.1f} ms", flush=True)
    print(f"done: {total['n']:,} claims, {total['errors']} errors")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://host.docker.internal:18080")
    ap.add_argument("--months", type=int, nargs="*")
    ap.add_argument("--seconds-per-month", type=float, default=15.0)
    ap.add_argument("--concurrency", type=int, default=8)
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
