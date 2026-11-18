"""Lab 13 -- properties your monitors must have.  PROVIDED -- do not weaken.

    pytest -q labs/lab13/test_monitors.py

Small synthetic data with known answers. None of these needs the prediction log.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor as M  # noqa: E402

rng = np.random.default_rng(0)


def test_psi_is_zero_for_the_same_distribution():
    x = pd.Series(rng.normal(size=5000))
    assert M.psi(x, x.sample(frac=1, random_state=1)) < 1e-9
    c = pd.Series(rng.choice(["app", "branch", "email"], size=5000))
    assert M.psi(c, c.copy()) < 1e-9


def test_psi_sees_a_shift_and_a_new_category():
    x = pd.Series(rng.normal(size=5000))
    assert M.psi(x, x + 1.0) > 0.25                      # one standard deviation: significant
    assert M.psi(x, x + 0.02) < 0.01                     # a hair: nothing
    ref = pd.Series(["a"] * 500 + ["b"] * 500)
    cur = pd.Series(["a"] * 400 + ["b"] * 400 + ["c"] * 200)
    v = M.psi(ref, cur)
    assert np.isfinite(v) and v > 0.25                   # a category never seen in training


def _month(n=400, p=0.2, y_rate=0.2, col="diagnosis_group", val="cataract"):
    d = pd.DataFrame({s: "x" for s in M.SLICES}, index=range(n))
    d[col] = val
    d["p_reject"] = p
    d["y"] = (np.arange(n) < round(y_rate * n)).astype(int)
    return d


def test_calibration_z_is_small_when_honest_and_large_when_not():
    honest = M.calibration_slices(_month(p=0.2, y_rate=0.2))
    assert abs(honest.loc["diagnosis_group=cataract", "z"]) < 0.5
    assert honest.loc["diagnosis_group=cataract", "expected"] == pytest.approx(80)
    wrong = M.calibration_slices(_month(p=0.9, y_rate=0.05))   # predicted 90%, 5% happened
    assert wrong.loc["diagnosis_group=cataract", "z"] < -10


def test_small_slices_are_skipped():
    assert "diagnosis_group=cataract" not in M.calibration_slices(_month(n=20)).index


def test_business_cost_matches_lab8():
    d = pd.DataFrame({"decision": ["auto_approve", "auto_approve", "review", "review"],
                      "y": [0, 1, 1, 0], "claim_amount": [10_000, 50_000, 70_000, 5_000],
                      "p_reject": [0.01, 0.02, 0.9, 0.3]})
    b = M.business(d)
    assert b["cost_per_claim_inr"] == pytest.approx((50_000 + 2 * M.REVIEW_COST) / 4)
    assert b["automation_rate"] == 0.5 and b["bad_claims_paid"] == 1


def test_subgroup_ratio_needs_no_labels():
    d = pd.DataFrame({"language": ["en"] * 100 + ["hi-en"] * 100,
                      "decision": ["auto_approve"] * 10 + ["review"] * 90 + ["auto_approve"] * 4 + ["review"] * 96})
    s = M.subgroups(d, labelled=False)
    assert s["automation_ratio"] == pytest.approx(0.4)
    assert "auc_gap" not in s
