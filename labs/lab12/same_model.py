#!/usr/bin/env python3
"""Lab 12 -- is the model this commit BUILDS the model this commit CLAIMS?  PROVIDED.

    dvc repro && python labs/lab12/same_model.py

CI never trusts a model file someone uploaded. It rebuilds the model from the
committed code and data, then compares the fresh prediction fingerprint
(artifacts/lab08/metrics.json, just written by `dvc repro`) with the one
committed in git. They differ when someone changed code or params and committed
without running `dvc repro` -- the metrics in the repo then describe a model
nobody can build from it.

Only the fingerprint is compared, not the whole file: metrics.json also records
the machine it was built on, and a teammate on an Intel laptop builds the same
model (Lab 8 measured it) on a different machine.

Exit 0 = same model, 1 = different, 2 = cannot compare.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
METRICS = "artifacts/lab08/metrics.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def main() -> None:
    committed = subprocess.run(["git", "show", f"HEAD:{METRICS}"], cwd=ROOT, capture_output=True, text=True)
    try:
        want = json.loads(committed.stdout)["prediction_fingerprint"]
        got = json.loads((ROOT / METRICS).read_text())["prediction_fingerprint"]
    except (json.JSONDecodeError, KeyError, FileNotFoundError) as exc:
        print(f"CANNOT COMPARE: {exc!r} -- is {METRICS} committed, and did `dvc repro` run?")
        sys.exit(2)
    if not (HEX64.match(want) and HEX64.match(got)):
        print(f"CANNOT COMPARE: not a fingerprint: committed {want!r}, built {got!r}")
        sys.exit(2)
    print(f"committed  {want}\nbuilt      {got}")
    if want != got:
        print("DIFFERENT: the committed metrics describe a model this commit does not build.\n"
              "Run `dvc repro` and commit dvc.lock and metrics.json with the change.")
        sys.exit(1)
    print("SAME MODEL")


if __name__ == "__main__":
    main()
