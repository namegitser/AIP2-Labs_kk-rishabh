#!/usr/bin/env python3
"""Lab 11 -- how sure is the operating point?  PROVIDED.

    python labs/lab11/bootstrap.py                 # the cost-optimal threshold in operating_point.json
    python labs/lab11/bootstrap.py --threshold 0.018

Resamples the holdout 1,000 times (fixed seed) and recomputes the cost per
claim AT A FIXED THRESHOLD each time. Reports the 95% interval and the share of
resamples in which the model beats reviewing everything (Rs 500 a claim).
Re-choosing the threshold on every resample would be optimistic: the threshold
you deploy is the one you chose once.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def find_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / "pyproject.toml").exists():
            return d
    raise FileNotFoundError(f"no pyproject.toml above {start}")


ROOT = find_root(Path(__file__).resolve().parent)
REVIEW_COST = 500


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--resamples", type=int, default=1000)
    a = ap.parse_args()
    art = ROOT / "artifacts/lab08"
    t = a.threshold
    if t is None:
        t = json.loads((art / "operating_point.json").read_text())["policies"]["cost_optimal"]["threshold"]
    claims = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    hold = claims[claims["month_index"].between(12, 13)].merge(
        pd.read_parquet(art / "predictions.parquet"), on="claim_id").sort_values("claim_id")
    p, y, amt = hold["p_reject"].to_numpy(), hold["rejected"].to_numpy().astype(int), hold["claim_amount"].to_numpy()
    n = len(y)

    def cost(i: np.ndarray) -> float:
        auto = p[i] < t
        return float((amt[i][auto & (y[i] == 1)].sum() + REVIEW_COST * (~auto).sum()) / n)

    rng = np.random.default_rng(20261005)
    boots = np.array([cost(rng.integers(0, n, n)) for _ in range(a.resamples)])
    point = cost(np.arange(n))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    auto = p < t
    print(f"threshold {t}   holdout n = {n:,}   bad claims paid {int((auto & (y == 1)).sum())}   automated {auto.mean():.1%}")
    print(f"Rs/claim {point:,.0f}   95% interval Rs {lo:,.0f} - {hi:,.0f}   ({a.resamples:,} resamples)")
    print(f"beats reviewing everything (Rs {REVIEW_COST}) in {(boots < REVIEW_COST).mean():.1%} of resamples")


if __name__ == "__main__":
    main()
