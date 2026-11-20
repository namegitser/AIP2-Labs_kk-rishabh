#!/usr/bin/env python3
"""Lab 13 -- the model monitor.  Plumbing PROVIDED; the four monitors are YOURS.

    python labs/lab13/monitor.py fetch                  # prediction log: prod volume -> artifacts/monitoring/
    python labs/lab13/monitor.py report --as-of 16      # what we knew at the end of month 16
    python labs/lab13/monitor.py history                # the gate, as of every month 13..24

A batch job, not a dashboard. The dashboard (Grafana) answers "is the service
healthy right now?". This answers "is the model still right?", and it can only
answer with what was known at the time:

  * inputs and scores for a month are known the day the claims arrive;
  * outcomes (labels) arrive ONE MONTH LATE -- review and audit take time.
    So "as of month 16" means inputs up to month 16, labels up to month 15.

Three monitors, one gate:
  1. INPUT DRIFT    PSI of each feature: this month vs the training months (0-11)
  2. PERFORMANCE    with labels: the business cost, and calibration by slice --
                    expected rejections (sum of scores) vs observed, per group
  3. SUBGROUPS      the same service for both languages? automation rate and AUC

The measuring and plumbing are PROVIDED. The four functions under YOURS are yours.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np  # noqa: F401  -- you will need it
import pandas as pd
import yaml
from sklearn.metrics import roc_auc_score  # noqa: F401  -- you will need it

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
OUT = ROOT / "artifacts/monitoring"
LOG = OUT / "predictions.jsonl"
REVIEW_COST = 500
LABEL_DELAY_MONTHS = 1
FIRST_PROD_MONTH = 12
SLICES = ["diagnosis_group", "tenure_band", "channel", "plan", "language"]


# ── data: what the service logged, what training saw, what we learn later ─────────
def fetch() -> None:
    """Copy the prediction log out of the prod volume (no host paths: works on every OS)."""
    OUT.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["docker", "run", "--rm", "-v", "aip2-prod-predictions:/p:ro", "nginx:1.29-alpine",
                        "sh", "-c", "cat /p/*.jsonl"], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout:
        raise SystemExit(f"no prediction log in volume aip2-prod-predictions: {r.stderr.strip()}")
    LOG.write_text(r.stdout)
    print(f"fetched {r.stdout.count(chr(10)):,} decisions -> {LOG.relative_to(ROOT)}")


def tenure_band(t: pd.Series) -> pd.Series:
    return pd.cut(t, [-1, 12, 24, 48, 1e9], labels=["0-12", "12-24", "24-48", "48+"]).astype(str)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(production decisions with month and label, training reference)."""
    if not LOG.exists():
        raise SystemExit("no prediction log -- run: python labs/lab13/monitor.py fetch")
    pred = pd.read_json(LOG, lines=True, dtype={"claim_id": str})
    pred = pred.drop_duplicates("claim_id", keep="last")          # a replay run twice
    claims = pd.read_parquet(ROOT / "data/claims/claims.parquet",
                             columns=["claim_id", "month_index", "rejected", "claim_amount"])
    pred = pred.drop(columns=["claim_amount"]).merge(claims, on="claim_id", how="left")
    pred["y"] = pred["rejected"].astype(int)
    ref = pd.read_parquet(ROOT / "artifacts/features/claims_features.parquet")
    ref = ref[ref["month_index"] <= 11].copy()
    scores = pd.read_parquet(ROOT / "artifacts/lab08/predictions.parquet")
    ref = ref.merge(scores, on="claim_id", how="left")
    for df in (pred, ref):
        df["tenure_band"] = tenure_band(df["policy_tenure_months"])
    return pred, ref


# ════════════════════════════════════════════════════════════════════════════
#  YOURS -- the four monitors.
# ════════════════════════════════════════════════════════════════════════════
def psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    """Population Stability Index of `current` against `reference`.

        PSI = sum over bins of (a - e) * ln(a / e)
        e = share of the reference in the bin, a = share of current in the bin

    Categorical (or boolean) columns: one bin per value (take the union of the
    values seen in either). Numeric columns: `bins` quantile bins of the
    REFERENCE (np.quantile), with current values clipped into its range.
    Floor every share at 1e-4, so an empty bin cannot divide by zero.
    test_monitors.py checks the three properties that matter.
    """
    ref = reference.dropna()
    cur = current.dropna()
    if len(ref) == 0 or len(cur) == 0:
        return 0.0

    is_cat = not pd.api.types.is_numeric_dtype(ref) or pd.api.types.is_bool_dtype(ref)

    if is_cat:
        cats = sorted(set(ref.unique()) | set(cur.unique()))
        ref_vc = ref.value_counts()
        cur_vc = cur.value_counts()
        e = np.array([ref_vc.get(c, 0) / len(ref) for c in cats], dtype=float)
        a = np.array([cur_vc.get(c, 0) / len(cur) for c in cats], dtype=float)
    else:
        q = np.linspace(0, 1, bins + 1)
        edges = np.quantile(ref, q)
        edges = np.unique(edges)
        if len(edges) <= 1:
            return 0.0
        cur_clipped = np.clip(cur, edges[0], edges[-1])
        edges[0] = -np.inf
        edges[-1] = np.inf
        ref_binned = pd.cut(ref, bins=edges)
        cur_binned = pd.cut(cur_clipped, bins=edges)
        ref_vc = ref_binned.value_counts(sort=False)
        cur_vc = cur_binned.value_counts(sort=False)
        e = ref_vc.to_numpy(dtype=float) / len(ref)
        a = cur_vc.to_numpy(dtype=float) / len(cur)

    e = np.maximum(e, 1e-4)
    a = np.maximum(a, 1e-4)
    return float(np.sum((a - e) * np.log(a / e)))


def calibration_slices(month: pd.DataFrame) -> pd.DataFrame:
    """Is the model's score still an honest probability, slice by slice?

    For each column in SLICES and each value with at least 30 claims in `month`:
        n         claims in the slice
        observed  claims actually rejected (month["y"].sum())
        expected  rejections the model predicted: the SUM of p_reject
        z         (observed - expected) / sqrt(sum of p * (1 - p))
    Return a DataFrame indexed by "column=value" (e.g. "diagnosis_group=cataract").
    """
    rows = {}
    for col in SLICES:
        if col not in month.columns:
            continue
        for val, sub in month.groupby(col, observed=True):
            n = len(sub)
            if n < 30:
                continue
            observed = float(sub["y"].sum())
            p = sub["p_reject"].to_numpy(dtype=float)
            expected = float(p.sum())
            var = float(np.sum(p * (1.0 - p)))
            z = (observed - expected) / np.sqrt(var) if var > 0 else 0.0
            rows[f"{col}={val}"] = {"n": n, "observed": observed, "expected": expected, "z": z}
    if not rows:
        return pd.DataFrame(columns=["n", "observed", "expected", "z"])
    return pd.DataFrame.from_dict(rows, orient="index")


def business(month: pd.DataFrame) -> dict:
    """What the model cost the business, against reviewing everything (Lab 8's cost).

    A review costs REVIEW_COST; an auto-approved claim that should have been
    rejected costs its claim_amount. Return cost_per_claim_inr, automation_rate,
    bad_claims_paid, and auc (sklearn roc_auc_score of y against p_reject).
    """
    n = len(month)
    if n == 0:
        return {"cost_per_claim_inr": 0.0, "automation_rate": 0.0, "bad_claims_paid": 0, "auc": 0.0}

    is_auto = month["decision"] == "auto_approve"
    is_review = month["decision"] == "review"
    bad_claims = is_auto & (month["y"] == 1)

    bad_claims_paid = int(bad_claims.sum())
    loss = float(month.loc[bad_claims, "claim_amount"].sum())
    reviews = int(is_review.sum())
    total_cost = loss + reviews * REVIEW_COST

    cost_per_claim = float(total_cost / n)
    automation_rate = float(is_auto.mean())
    try:
        auc = float(roc_auc_score(month["y"], month["p_reject"]))
    except ValueError:
        auc = float("nan")

    return {
        "cost_per_claim_inr": cost_per_claim,
        "automation_rate": automation_rate,
        "bad_claims_paid": bad_claims_paid,
        "auc": auc,
    }


def subgroups(month: pd.DataFrame, labelled: bool) -> dict:
    """Do Hinglish and English claims get the same service, and the same model?

    Always (no labels needed): automation_en, automation_hi_en, and
    automation_ratio = hi-en rate / en rate.
    Only when labelled: auc_gap = AUC(en) - AUC(hi-en).
    """
    en = month[month["language"] == "en"]
    hi = month[month["language"] == "hi-en"]

    rate_en = float((en["decision"] == "auto_approve").mean()) if len(en) > 0 else 0.0
    rate_hi = float((hi["decision"] == "auto_approve").mean()) if len(hi) > 0 else 0.0
    ratio = float(rate_hi / rate_en) if rate_en > 0 else 0.0

    res = {
        "automation_en": rate_en,
        "automation_hi_en": rate_hi,
        "automation_ratio": ratio,
    }

    if labelled:
        try:
            auc_en = float(roc_auc_score(en["y"], en["p_reject"]))
            auc_hi = float(roc_auc_score(hi["y"], hi["p_reject"]))
            res["auc_gap"] = float(auc_en - auc_hi)
        except (ValueError, KeyError):
            res["auc_gap"] = 0.0

    return res


# ════════════════════════════════════════════════════════════════════════════
#  PROVIDED -- the report and the gate.
# ════════════════════════════════════════════════════════════════════════════
def report(pred: pd.DataFrame, ref: pd.DataFrame, as_of: int, bounds: dict) -> dict:
    """Everything known at the end of month `as_of`, and the alerts it raises."""
    feats = [c for c in pred.columns if c in ref.columns and c not in
             ("claim_id", "claim_date", "month_index", "rejected", "y", "tenure_band", "policy_id")]
    now = pred[pred["month_index"] == as_of]
    labelled_month = as_of - LABEL_DELAY_MONTHS
    alerts: list[str] = []
    r: dict = {"as_of": as_of, "n": len(now)}

    # 1 · input drift: this month's inputs vs training
    drift = {f: psi(ref[f], now[f]) for f in feats + ["p_reject"]}
    r["psi"] = {k: round(v, 3) for k, v in sorted(drift.items(), key=lambda kv: -kv[1])[:5]}
    for f, v in drift.items():
        if v > bounds["input_drift"]["psi_max"]:
            alerts.append(f"input drift: PSI {f} = {v:.2f} > {bounds['input_drift']['psi_max']}")

    # 2 · performance: the most recent month with labels, and the baseline months
    if labelled_month >= FIRST_PROD_MONTH:
        lab = pred[pred["month_index"] == labelled_month]
        b = business(lab)
        r["business"] = {k: round(v, 4) for k, v in b.items()}
        window = pred[pred["month_index"].between(labelled_month - 2, labelled_month)]
        rolling = business(window)["cost_per_claim_inr"]
        r["cost_3m_inr"] = round(rolling, 1)
        if rolling > bounds["performance"]["cost_3m_max_inr"]:
            alerts.append(f"performance: 3-month cost ₹{rolling:.0f}/claim > "
                          f"₹{bounds['performance']['cost_3m_max_inr']} (review everything)")
        base = pred[pred["month_index"].between(FIRST_PROD_MONTH, FIRST_PROD_MONTH + 1)]
        z_now = calibration_slices(lab)["z"]
        z_base = pd.concat([calibration_slices(g)["z"] for _, g in base.groupby("month_index")],
                           axis=1).mean(axis=1)
        moved = (z_now - z_base.reindex(z_now.index).fillna(0)).dropna()
        lim = bounds["performance"]["slice_z_change_max"]
        r["slices_moved"] = {k: round(v, 1) for k, v in moved[moved.abs() > lim].sort_values().items()}
        for k, v in r["slices_moved"].items():
            alerts.append(f"performance: calibration of {k} moved {v:+.1f} z (month {labelled_month})")

    # 3 · subgroups
    s = subgroups(now, labelled=False)
    if labelled_month >= FIRST_PROD_MONTH:
        s["auc_gap"] = subgroups(pred[pred["month_index"] == labelled_month], labelled=True)["auc_gap"]
    r["subgroups"] = {k: round(v, 3) for k, v in s.items()}
    if s["automation_ratio"] < bounds["subgroups"]["automation_ratio_min"]:
        alerts.append(f"subgroup: hi-en automated at {s['automation_ratio']:.2f}x the en rate "
                      f"(< {bounds['subgroups']['automation_ratio_min']})")
    if s.get("auc_gap", 0) > bounds["subgroups"]["auc_gap_max"]:
        alerts.append(f"subgroup: AUC gap en - hi-en {s['auc_gap']:.3f} > {bounds['subgroups']['auc_gap_max']}")
    r["alerts"] = alerts
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    rp = sub.add_parser("report")
    rp.add_argument("--as-of", type=int, required=True)
    sub.add_parser("history")
    for p in sub.choices.values():
        p.add_argument("--gate", default=str(ROOT / "labs/lab13/monitor_gate.yaml"))
    a = ap.parse_args()
    if a.cmd == "fetch":
        return fetch()
    bounds = yaml.safe_load(Path(a.gate).read_text()) or {}
    unset = [f"{g}.{k}" for g, v in bounds.items() for k, x in (v or {}).items() if x is None]
    if not bounds or unset:
        print(f"CANNOT EVALUATE: {a.gate} leaves bounds unset: {', '.join(unset) or 'all'}. "
              "A monitor with no threshold never fires.")
        sys.exit(2)
    pred, ref = load()
    months = sorted(pred["month_index"].unique())
    if a.cmd == "report":
        r = report(pred, ref, a.as_of, bounds)
        print(json.dumps(r, indent=2, ensure_ascii=False))
        sys.exit(1 if r["alerts"] else 0)
    first: dict[str, int] = {}
    print(f"{'as of':>5}  {'n':>5}  {'top PSI':<24} {'cost 3m':>8} {'auto hi/en':>10}  alerts")
    for m in months:
        r = report(pred, ref, int(m), bounds)
        top = next(iter(r["psi"].items()))
        print(f"{m:>5}  {r['n']:>5}  {top[0] + ' ' + str(top[1]):<24} {r.get('cost_3m_inr', ''):>8} "
              f"{r['subgroups']['automation_ratio']:>10}  {len(r['alerts'])}")
        for al in r["alerts"]:
            kind = al.split(":")[0]
            first.setdefault(kind, int(m))
    print("\nfirst month each monitor fired:", json.dumps(first))


if __name__ == "__main__":
    main()
