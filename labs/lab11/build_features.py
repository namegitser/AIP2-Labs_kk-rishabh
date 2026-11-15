#!/usr/bin/env python3
"""Lab 11 -- the training-side feature path.  PROVIDED -- the logic is yours, in features.py.

    python labs/lab11/build_features.py          # or: dvc repro  (the `features` stage)

Writes:
    artifacts/features/claims_features.parquet   the claims, with claims_in_last_90d
                                                 recomputed by YOUR definition, and the
                                                 batch job's value kept as
                                                 claims_in_last_90d_batch
    artifacts/features/history.parquet           claim_id, policy_id, claim_date only --
                                                 what the service needs to compute the
                                                 same feature at request time

This file deliberately contains no feature logic. If it did, there would be two
definitions again.
"""
from __future__ import annotations

import sys
from pathlib import Path


def find_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / "pyproject.toml").exists():
            return d
    raise FileNotFoundError(f"no pyproject.toml above {start}")


ROOT = find_root(Path(__file__).resolve().parent)
sys.path.insert(0, str(ROOT / "labs/lab11"))

import pandas as pd  # noqa: E402

import features as F  # noqa: E402

OUT = ROOT / "artifacts/features"


def main() -> None:
    claims = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    history = claims[["claim_id", "policy_id", "claim_date"]]
    out = F.add_point_in_time_features(claims, F.History.from_frame(history))
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT / "claims_features.parquet", index=False)
    history.to_parquet(OUT / "history.parquet", index=False)
    print(f"{len(out):,} claims; claims_in_last_90d mean {out['claims_in_last_90d'].mean():.3f} "
          f"(batch job: {out['claims_in_last_90d_batch'].mean():.3f})")


if __name__ == "__main__":
    main()
