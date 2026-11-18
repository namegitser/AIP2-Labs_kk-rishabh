#!/usr/bin/env python3
"""Lab 12 -- the canary check.  Measurement PROVIDED; judge() is YOURS.

    python labs/lab12/canary_check.py                   # against the prod router
    python labs/lab12/canary_check.py --requests 1000
    python labs/lab12/canary_check.py --measure-only     # print the pools, judge nothing

deploy.py runs this while a canary takes a share of traffic. Exit 0 = promote,
exit 1 = roll back. It sends real claims through the router, splits the answers
by the pool that served them (the router's X-Pool header: stable, baseline,
canary), and asks two questions:

  1. HEALTH   -- is the canary failing or slow, compared with the BASELINE (the
                 old version, started fresh, given the same share of traffic)?
  2. FIDELITY -- does the canary answer exactly as the model we evaluated in CI?
                 Every claim the canary served is re-scored here, in-process, with
                 the SAME service code (labs/lab11/app.py), the bundle in
                 artifacts/bundle and the history in artifacts/features. Any
                 difference is the image, the environment or the data -- never
                 the model. Lab 11's skew, checked on the live system.

Measurement is PROVIDED. `judge()` -- what counts as a failed canary -- is YOURS.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import os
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


def sample_claims(n: int, seed: int) -> list[dict]:
    """n claims from the months after training, in a fixed random order."""
    df = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    rows = df[df["month_index"].between(12, 13)].sample(n=n, random_state=seed)[FIELDS].copy()
    rows["claim_date"] = rows["claim_date"].dt.date.astype(str)
    return [{k: (v.item() if hasattr(v, "item") else v) for k, v in r.items()}
            for r in rows.to_dict(orient="records")]


async def send(url: str, claims: list[dict], concurrency: int) -> list[dict]:
    """POST each claim to /predict; record pool, status, latency and the answer."""
    queue: asyncio.Queue = asyncio.Queue()
    for c in claims:
        queue.put_nowait(c)
    out: list[dict] = []

    async def worker(client: httpx.AsyncClient) -> None:
        while not queue.empty():
            c = queue.get_nowait()
            t0 = time.perf_counter()
            try:
                r = await client.post("/predict", json=c)
                rec = {"pool": r.headers.get("x-pool", "?"), "status": r.status_code,
                       "ms": (time.perf_counter() - t0) * 1000, "claim": c}
                if r.status_code == 200:
                    rec["answer"] = r.json()
            except httpx.HTTPError as exc:
                rec = {"pool": "?", "status": type(exc).__name__,
                       "ms": (time.perf_counter() - t0) * 1000, "claim": c}
            out.append(rec)

    async with httpx.AsyncClient(base_url=url, timeout=10) as client:
        await asyncio.gather(*(worker(client) for _ in range(concurrency)))
    return out


def rescore(claims: list[dict]) -> tuple[dict[str, float], str]:
    """p_reject for each claim from the service code run IN-PROCESS on the local bundle."""
    os.environ["MODEL_DIR"] = str(ROOT / "artifacts/bundle")
    os.environ["HISTORY_PATH"] = str(ROOT / "artifacts/features/history.parquet")
    spec = importlib.util.spec_from_file_location("svc", ROOT / "labs/lab11/app.py")
    svc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(svc)
    svc.load_bundle()
    svc.load_history()
    decided = svc.decide([svc.Claim(**c) for c in claims])
    return {d.claim_id: d.p_reject for d in decided}, svc.STATE["version"]


def summarise(records: list[dict], pool: str, offline: dict[str, float] | None) -> dict:
    rs = [r for r in records if r["pool"] == pool]
    ok = [r for r in rs if r["status"] == 200]
    ms = sorted(r["ms"] for r in ok)
    s = {"pool": pool, "n": len(rs), "errors": len(rs) - len(ok),
         "error_rate": (len(rs) - len(ok)) / len(rs) if rs else 0.0,
         "p50_ms": statistics.median(ms) if ms else float("nan"),
         "p95_ms": float(np.percentile(ms, 95)) if ms else float("nan"),
         "automation_rate": (sum(r["answer"]["decision"] == "auto_approve" for r in ok) / len(ok)
                             if ok else float("nan")),
         "versions": sorted({r["answer"]["model_version"] for r in ok})}
    if offline is not None and ok:
        diffs = [abs(r["answer"]["p_reject"] - offline[r["claim"]["claim_id"]]) for r in ok]
        s["max_abs_diff"] = max(diffs)
        s["n_differ"] = sum(d > 1e-6 for d in diffs)
    return s


# ════════════════════════════════════════════════════════════════════════════
#  YOURS -- what makes a canary fail.
# ════════════════════════════════════════════════════════════════════════════
MIN_CANARY_N = 20          # below this you cannot tell anything: fail closed


def judge(pools: dict[str, dict], local_version: str) -> list[str]:
    """Return the reasons to roll back. An empty list means promote.

    pools["stable"], pools["baseline"], pools["canary"] are summarise() dicts:
        n, errors, error_rate, p50_ms, p95_ms, automation_rate, versions
        and for the canary only: n_differ, max_abs_diff  (the fidelity check)
    local_version: the model_version of the bundle CI evaluated (artifacts/bundle).

    Four decisions justified from the noise run (RUNSHEET 3.1 & CODE_GUIDE §4):
    """
    problems: list[str] = []
    canary = pools["canary"]
    baseline = pools["baseline"]

    # 1. Too little traffic: In 3.1 noise run, 400 requests routed ~35-45 to canary (10%).
    #    Below 20 requests we cannot make statistical inferences with confidence; fail closed.
    if canary["n"] < MIN_CANARY_N:
        problems.append(f"too few requests to judge: canary n={canary['n']} < {MIN_CANARY_N}")

    # 2. Errors: In 3.1 noise run, error count was 0 across all runs. Any 500 error or
    #    an error rate higher than baseline warrants immediate rollback.
    if canary["errors"] > 0 or canary["error_rate"] > baseline["error_rate"]:
        problems.append(f"canary errors: {canary['errors']} (rate {canary['error_rate']:.2%}) "
                        f"vs baseline {baseline['errors']} (rate {baseline['error_rate']:.2%})")

    # 3. Latency: Measured against baseline (equal 10% load), NOT stable (which handles 80% load).
    #    In 3.1 noise run, canary/baseline p95 ratio was 0.87-1.70 (median 1.10).
    #    We allow normal jitter up to 2.2x baseline p95 (or baseline + 15ms slack).
    #    A real thread/lock regression (e.g. without OMP_NUM_THREADS=1, RUNSHEET 3.3)
    #    jumps to 5.0x (55.6ms vs 11.1ms), which trips rollback cleanly.
    max_allowed_p95 = max(pools["baseline"]["p95_ms"] * 2.2, pools["baseline"]["p95_ms"] + 15.0)
    if canary["p95_ms"] > max_allowed_p95:
        problems.append(f"canary p95 too slow: {canary['p95_ms']:.1f}ms > {max_allowed_p95:.1f}ms "
                        f"(baseline: {pools['baseline']['p95_ms']:.1f}ms)")

    # 4. Fidelity: The canary must serve the exact model version evaluated by CI,
    #    and predictions must match the offline rescoring within floating-point tolerance (max_diff <= 1e-3).
    if canary["versions"] != [local_version]:
        problems.append(f"canary served version {canary['versions']}, expected [{local_version}]")

    if canary.get("max_abs_diff", 0.0) > 1e-3:
        problems.append(f"canary predictions differ from offline rescore: "
                        f"max_abs_diff={canary['max_abs_diff']:.6f} > 0.001")

    return problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://host.docker.internal:18080")
    ap.add_argument("--requests", type=int, default=400)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--seed", type=int, default=None, help="default: a new sample each run")
    ap.add_argument("--measure-only", action="store_true", help="print the pools; do not judge")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else int(time.time())
    claims = sample_claims(a.requests, seed)
    offline, local_version = rescore(claims)
    t0 = time.perf_counter()
    records = asyncio.run(send(a.url, claims, a.concurrency))
    took = time.perf_counter() - t0
    pools = {name: summarise(records, name, offline if name == "canary" else None)
             for name in ("stable", "baseline", "canary")}
    unknown = sum(r["pool"] not in pools for r in records)
    print(f"canary check: {len(records)} claims in {took:.1f}s (seed {seed})")
    for s in pools.values():
        line = (f"  {s['pool']:<8} n={s['n']:<4} errors={s['errors']:<3} p50={s['p50_ms']:.1f}ms "
                f"p95={s['p95_ms']:.1f}ms auto={s['automation_rate']:.1%} {','.join(s['versions'])}")
        if "n_differ" in s:
            line += f"  differ={s['n_differ']}"
        print(line)
    if unknown:
        print(f"  {unknown} answers had no X-Pool header (router down?)")
    if a.measure_only:
        return
    problems = judge(pools, local_version)
    if unknown:
        problems.append(f"{unknown} requests never reached a pool")
    for p in problems:
        print(f"  FAIL  {p}")
    print("  verdict: " + ("ROLL BACK" if problems else "PROMOTE"))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
