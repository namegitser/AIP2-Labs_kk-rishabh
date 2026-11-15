#!/usr/bin/env python3
"""Lab 11 -- load generator for the v2 contract (policy_id + claim_date; no
client-side claims_in_last_90d).  PROVIDED.  Otherwise identical to Lab 9's.

    python labs/lab11/load.py --concurrency 8 --seconds 15
    python labs/lab11/load.py --batch 50 --concurrency 4

The default --url is your service container as seen from INSIDE the course
container: http://host.docker.internal:18001. (`localhost` in here means the
course container itself, where nothing is listening on 18001.)

Closed-loop: each of N workers sends a request, waits for the answer, sends the
next. Reports throughput and the latency distribution -- p50, p95, p99 -- because
the mean hides exactly the requests your users complain about.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import statistics
import time
from pathlib import Path

import httpx
import pandas as pd

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
FIELDS = ["claim_id", "policy_id", "claim_date", "plan", "sum_insured", "eldest_age", "declared_ped",
          "policy_tenure_months", "language", "city_tier", "channel", "diagnosis_group",
          "admission_type", "hospital_network", "claim_route", "claim_amount",
          "claim_to_si_ratio", "length_of_stay_days", "room_rent_ratio",
          "documents_complete", "notified_on_time"]


def claims(n: int = 2000) -> list[dict]:
    df = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    rows = df[df["month_index"].between(12, 13)].head(n)[FIELDS].copy()
    rows["claim_date"] = rows["claim_date"].dt.date.astype(str)
    return [{k: (v.item() if hasattr(v, "item") else v) for k, v in r.items()}
            for r in rows.to_dict(orient="records")]


async def worker(client, path, payloads, stop, lat, errors, batch):
    i = 0
    while time.perf_counter() < stop:
        if batch:
            body = {"claims": [payloads[(i + k) % len(payloads)] for k in range(batch)]}
        else:
            body = payloads[i % len(payloads)]
        i += batch or 1
        t0 = time.perf_counter()
        try:
            r = await client.post(path, json=body)
            if r.status_code != 200:
                errors.append(r.status_code)
                continue
        except httpx.HTTPError as exc:
            errors.append(type(exc).__name__)
            continue
        lat.append((time.perf_counter() - t0) * 1000)


async def run(url: str, conc: int, seconds: float, batch: int) -> dict:
    payloads = claims()
    path = "/predict/batch" if batch else "/predict"
    lat: list[float] = []
    errors: list = []
    limits = httpx.Limits(max_connections=conc, max_keepalive_connections=conc)
    async with httpx.AsyncClient(base_url=url, timeout=30, limits=limits) as client:
        await client.post(path, json={"claims": payloads[:1]} if batch else payloads[0])  # warm
        stop = time.perf_counter() + seconds
        t0 = time.perf_counter()
        await asyncio.gather(*(worker(client, path, payloads, stop, lat, errors, batch)
                               for _ in range(conc)))
        wall = time.perf_counter() - t0
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] if lat else float("nan")  # noqa: E731
    per = batch or 1
    return {"concurrency": conc, "batch": batch or 1, "requests": len(lat),
            "claims_per_s": round(len(lat) * per / wall, 1),
            "p50_ms": round(q(0.50), 1), "p95_ms": round(q(0.95), 1), "p99_ms": round(q(0.99), 1),
            "mean_ms": round(statistics.fmean(lat), 1) if lat else None, "errors": len(errors)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("CLAIMS_URL", "http://host.docker.internal:18001"))
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--batch", type=int, default=0, help="claims per request; 0 = single /predict")
    a = ap.parse_args()
    r = asyncio.run(run(a.url, a.concurrency, a.seconds, a.batch))
    print("  ".join(f"{k}={v}" for k, v in r.items()))


if __name__ == "__main__":
    main()
