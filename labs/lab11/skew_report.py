#!/usr/bin/env python3
"""Lab 11 -- how far apart are the two claims_in_last_90d, and what does it cost?  PROVIDED.

    python labs/lab11/skew_report.py --compare     # Part A: batch column vs your online definition
    python labs/lab11/skew_report.py --damage      # Part B: your Lab 8 model, evaluated vs served
    python labs/lab11/skew_report.py --damage --model-dir artifacts/lab08 --threshold 0.018

It imports YOUR definition from labs/lab11/features.py, so it measures the
skew between the batch job and what you wrote -- not between the batch job and
some answer key.

--damage takes the Lab 8 model (trained on the batch column) and scores the
holdout twice:
    as evaluated   with the batch column         -- what your Lab 8 numbers used
    as served      with the point-in-time value  -- what the service can know
and reports AUC plus the business numbers at the operating threshold.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score


def find_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / "pyproject.toml").exists():
            return d
    raise FileNotFoundError(f"no pyproject.toml above {start}")


ROOT = find_root(Path(__file__).resolve().parent)
sys.path[:0] = [str(ROOT / "labs/lab11"), str(ROOT / "labs/lab08")]
import features as F                    # noqa: E402  -- yours
from train import load_params, prep     # noqa: E402  -- your Lab 8 prep()

REVIEW_COST = 500
OUT = ROOT / "artifacts/lab11"


def claims_with_both() -> pd.DataFrame:
    raw = pd.read_parquet(ROOT / "data/claims/claims.parquet").sort_values("claim_id").reset_index(drop=True)
    out = F.add_point_in_time_features(raw)
    if "claims_in_last_90d_batch" not in out:
        sys.exit("add_point_in_time_features() must keep the batch value as claims_in_last_90d_batch")
    return out


def compare(c: pd.DataFrame) -> dict:
    b, o = c["claims_in_last_90d_batch"], c["claims_in_last_90d"]
    r = {
        "n": len(c),
        "differ_rate": float((b != o).mean()),
        "differ_beyond_self_rate": float((b - 1 != o).mean()),
        "mean_batch": float(b.mean()), "mean_online": float(o.mean()),
        "online_greater_than_batch": int((o > b).sum()),
    }
    print(f"claims: {r['n']:,}")
    print(f"batch value != online value:            {r['differ_rate']:.1%}")
    print(f"batch value != online value + 1:        {r['differ_beyond_self_rate']:.1%}   "
          "(the +1 would be the claim counting itself)")
    print(f"mean   batch {r['mean_batch']:.3f}   online {r['mean_online']:.3f}")
    print(f"rows where online > batch: {r['online_greater_than_batch']}  (should be 0 -- why?)\n")
    tab = pd.crosstab(o.clip(upper=4).rename("online (4 = 4+)"), b.clip(upper=6).rename("batch (6 = 6+)"))
    print(tab.to_string())
    return r


def at(t: float, p: np.ndarray, y: np.ndarray, amount: np.ndarray) -> dict:
    auto = p < t
    bad = auto & (y == 1)
    return {"threshold": t, "automation_rate": float(auto.mean()),
            "bad_claims_paid": int(bad.sum()),
            "reject_recall": float((~auto)[y == 1].mean()),
            "cost_per_claim_inr": float((amount[bad].sum() + REVIEW_COST * (~auto).sum()) / len(y))}


def damage(c: pd.DataFrame, model_dir: Path, threshold: float | None) -> dict:
    params = load_params(ROOT / "labs/lab08/params.yaml")
    model = joblib.load(model_dir / "model.joblib")
    if threshold is None:
        op = json.loads((model_dir / "operating_point.json").read_text())
        threshold = op["policies"]["cost_optimal"]["threshold"]
    d = params["data"]
    hold = c[c["month_index"].between(*d["holdout_months"])].reset_index(drop=True)
    y = hold[d["label"]].to_numpy().astype(int)
    amount = hold["claim_amount"].to_numpy()

    evaluated = hold.assign(claims_in_last_90d=hold["claims_in_last_90d_batch"])
    p_eval = model.predict_proba(prep(evaluated, params))[:, 1]
    p_serv = model.predict_proba(prep(hold, params))[:, 1]

    r = {"threshold": threshold, "n_holdout": len(y),
         "auc_as_evaluated": float(roc_auc_score(y, p_eval)),
         "auc_as_served": float(roc_auc_score(y, p_serv)),
         "as_evaluated": at(threshold, p_eval, y, amount),
         "as_served": at(threshold, p_serv, y, amount),
         "decisions_that_change": int(((p_eval >= threshold) != (p_serv >= threshold)).sum())}
    e, s = r["as_evaluated"], r["as_served"]
    print(f"model: {model_dir / 'model.joblib'}   holdout n = {len(y):,}   threshold {threshold}\n")
    print(f"{'':<24}{'as evaluated':>14}{'as served':>12}")
    print(f"{'AUC':<24}{r['auc_as_evaluated']:>14.4f}{r['auc_as_served']:>12.4f}")
    for k, fmt in (("automation_rate", "{:.1%}"), ("reject_recall", "{:.3f}"),
                   ("bad_claims_paid", "{:d}"), ("cost_per_claim_inr", "₹{:,.0f}")):
        print(f"{k:<24}{fmt.format(e[k]):>14}{fmt.format(s[k]):>12}")
    print(f"\ndecisions that change between the two: {r['decisions_that_change']:,} of {len(y):,}")
    delta = (s["cost_per_claim_inr"] - e["cost_per_claim_inr"]) * 2000 * 365 / 1e7
    print(f"at 2,000 claims/day, as served costs ₹{delta:+.2f} crore/yr against what you evaluated")
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--damage", action="store_true")
    ap.add_argument("--model-dir", default=str(ROOT / "artifacts/lab08"))
    ap.add_argument("--threshold", type=float, default=None,
                    help="default: the cost-optimal threshold in <model-dir>/operating_point.json")
    a = ap.parse_args()
    if not (a.compare or a.damage):
        ap.error("pass --compare and/or --damage")
    c = claims_with_both()
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    if a.compare:
        report["compare"] = compare(c)
    if a.damage:
        print() if a.compare else None
        report["damage"] = damage(c, Path(a.model_dir), a.threshold)
    name = "skew_report.json" if Path(a.model_dir).name == "lab08" else f"skew_report_{Path(a.model_dir).name}.json"
    (OUT / name).write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
