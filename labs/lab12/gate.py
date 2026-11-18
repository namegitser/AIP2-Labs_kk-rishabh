#!/usr/bin/env python3
"""Lab 12 -- the evaluation gate: a test that fails when the MODEL got worse.  PROVIDED.

    python labs/lab12/gate.py                            # uses labs/lab12/gate.yaml
    python labs/lab12/gate.py --config my_gate.yaml

Reads what the pipeline wrote -- artifacts/lab08/metrics.json and
operating_point.json -- and checks every metric named in gate.yaml against its
bounds. Exit 0 = pass, 1 = a bound is broken, 2 = cannot evaluate.

The same shape as Module 1's Lab 7 gate (thresholds.yml, min/max per metric).
The mechanics are provided; **gate.yaml is yours**: which metrics, which bounds,
and a comment on each bound saying which measurement it came from.

Refuses to pass on nothing: a metric named in gate.yaml that the pipeline did
not produce is an error, not a skip. A gate with no bounds is an error too.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
ART = ROOT / "artifacts/lab08"


def measured() -> dict[str, float]:
    """Everything the gate may check, flattened to name -> number."""
    m = json.loads((ART / "metrics.json").read_text())
    op = json.loads((ART / "operating_point.json").read_text())
    chosen = op["policies"]["cost_optimal"]
    return {
        "holdout_auc": m["holdout_auc"],
        "holdout_reject_rate": m["holdout_reject_rate"],
        "n_iter": m["n_iter"],
        "threshold": chosen["threshold"],
        "cost_per_claim_inr": chosen["cost_per_claim_inr"],
        "automation_rate": chosen["automation_rate"],
        "bad_claims_paid": chosen["bad_claims_paid"],
        # what the business pays with no model at all -- the baseline to beat
        "review_everything_inr": op["policies"]["review_everything"]["cost_per_claim_inr"],
        "saving_vs_review_everything_inr":
            op["policies"]["review_everything"]["cost_per_claim_inr"] - chosen["cost_per_claim_inr"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "labs/lab12/gate.yaml"))
    a = ap.parse_args()
    try:
        values = measured()
    except (FileNotFoundError, KeyError, json.JSONDecodeError) as exc:
        print(f"CANNOT EVALUATE: {exc!r} -- did `dvc repro` run?")
        sys.exit(2)
    bounds = yaml.safe_load(Path(a.config).read_text()) or {}
    if not bounds:
        print(f"CANNOT EVALUATE: {a.config} sets no bounds. A gate that checks nothing passes everything.")
        sys.exit(2)

    failed = 0
    print(f"{'metric':<34}{'value':>12}{'min':>10}{'max':>10}  result")
    for name, b in bounds.items():
        if name not in values:
            print(f"{name:<34}{'MISSING':>12}  -- not produced by the pipeline "
                  f"(known: {', '.join(sorted(values))})")
            sys.exit(2)
        v, lo, hi = values[name], b.get("min"), b.get("max")
        ok = (lo is None or v >= lo) and (hi is None or v <= hi)
        failed += not ok
        print(f"{name:<34}{v:>12.4f}{'' if lo is None else lo:>10}{'' if hi is None else hi:>10}"
              f"  {'pass' if ok else 'FAIL'}")
    print(f"\ngate: {'FAILED -- ' + str(failed) + ' bound(s) broken' if failed else 'passed'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
