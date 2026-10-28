#!/usr/bin/env python3
"""Package the Lab 8 model into a servable bundle.  PROVIDED.

    python labs/lab09/bundle.py          # or: dvc repro  (the `bundle` stage)

A bundle is the model plus everything the service needs to use it correctly:
the feature order, which columns are categorical, the operating threshold from
Lab 8, and the fingerprint that proves which model this is. Shipping a bare
model.joblib and re-deriving the rest inside the service is how the threshold
ends up hard-coded as 0.5.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import sklearn
import yaml

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
SRC = ROOT / "artifacts" / "lab08"
OUT = ROOT / "artifacts" / "bundle"


def main() -> None:
    params = yaml.safe_load((ROOT / "labs/lab08/params.yaml").read_text())
    metrics = json.loads((SRC / "metrics.json").read_text())
    op = json.loads((SRC / "operating_point.json").read_text())
    f = params["features"]
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SRC / "model.joblib", OUT / "model.joblib")
    meta = {
        "model_version": f"claims-triage-{metrics['prediction_fingerprint'][:12]}",
        "features": f["numeric"] + f["categorical"] + f.get("boolean", []),
        "categorical": f["categorical"],
        "boolean": f.get("boolean", []),
        "threshold": op["policies"]["cost_optimal"]["threshold"],
        "prediction_fingerprint": metrics["prediction_fingerprint"],
        "holdout_auc": metrics["holdout_auc"],
        "trained_with": {"sklearn": sklearn.__version__},
    }
    (OUT / "metadata.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("model_version", "threshold", "holdout_auc")}, indent=2))


if __name__ == "__main__":
    main()
