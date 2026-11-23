#!/usr/bin/env python3
"""Lab 15 -- how many questions an hour can the sealed stack answer?  PROVIDED.

    python labs/lab15/load_ask.py --concurrency 1
    python labs/lab15/load_ask.py --concurrency 4

Sends Module 1's 45 golden questions to POST /ask through the gateway, each
ONCE, with N clients. Aurora caches answers per question (exact and semantic),
so a question asked twice measures the cache, not the model: restart the
service between runs (RUNSHEET 4.1) and never repeat a question within one.

Reports p50 / p95 latency and questions per hour. The sizing sheet turns those
into hardware for 2,000 questions a day.

Standard library only: runs in the course container (default URL) or natively
(--url http://localhost:18100).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import statistics
import time
import urllib.request
from pathlib import Path

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
GOLDEN = ROOT / "labs/lab15/aurora/data/eval/rag_golden.jsonl"
HOST = "host.docker.internal" if os.environ.get("AIP2_IN_CONTAINER") else "localhost"


def ask(url: str, q: str) -> tuple[float, bool, str]:
    t0 = time.perf_counter()
    req = urllib.request.Request(f"{url}/ask", data=json.dumps({"question": q}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            body = json.loads(r.read())
        return time.perf_counter() - t0, True, body.get("cached", "")
    except Exception as exc:  # noqa: BLE001 -- a failure is a data point
        return time.perf_counter() - t0, False, type(exc).__name__


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=f"http://{HOST}:18100")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--n", type=int, default=0, help="first N questions only")
    a = ap.parse_args()
    qs = [json.loads(line)["question"] for line in GOLDEN.read_text().splitlines() if line.strip()]
    if a.n:
        qs = qs[: a.n]
    t0 = time.perf_counter()
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        res = list(ex.map(lambda q: ask(a.url, q), qs))
    wall = time.perf_counter() - t0
    lat = sorted(r[0] for r in res if r[1])
    cached = sum(1 for r in res if r[1] and r[2] not in ("", "miss"))
    out = {"concurrency": a.concurrency, "questions": len(qs), "ok": len(lat),
           "errors": len(qs) - len(lat), "cache_hits": cached,
           "p50_s": round(statistics.median(lat), 2) if lat else None,
           "p95_s": round(lat[max(int(len(lat) * 0.95) - 1, 0)], 2) if lat else None,
           "wall_s": round(wall, 1), "questions_per_hour": round(len(lat) / wall * 3600)}
    fast = sum(1 for x in lat if x < 0.3)
    out["under_0.3s"] = fast
    print(json.dumps(out))
    if cached:
        print(f"WARNING: {cached} answers came from Aurora's answer cache: restart the service and run again")
    if fast:
        # Measured: Module 1's LLM-call cache (a volume, not the service's memory) survives
        # a restart and served a whole run in 0.1 s, reporting cached="miss" throughout.
        print(f"WARNING: {fast} answers took under 0.3 s -- no model answers that fast. A cache served them: "
              "start Aurora with AIRGAP_CACHE=0 and run again. These numbers are not the model's.")


if __name__ == "__main__":
    main()
