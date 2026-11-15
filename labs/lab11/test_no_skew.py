"""Lab 11 -- tests that fail if the skew returns.  Fixtures provided; the four tests are YOURS.

    MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \\
        pytest labs/lab11/test_no_skew.py -q

Four guards, each against a different way the skew comes back:

  1. test_service_uses_the_shared_definition
        someone re-implements the feature inside the service
  2. test_training_features_equal_online_features
        the training table was built some other way than the online function
  3. test_definition_never_sees_the_future
        someone "improves" the definition with a centred or forward window
  4. test_service_reproduces_the_pipeline
        end to end: the running service and the training pipeline disagree
        about the same claims (e.g. params.yaml points training back at the
        batch column)
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(d for d in (HERE, *HERE.parents) if (d / "pyproject.toml").exists())
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

FEATURES = ROOT / "artifacts/features/claims_features.parquet"
HISTORY = ROOT / "artifacts/features/history.parquet"
PREDICTIONS = ROOT / "artifacts/lab08/predictions.parquet"


@pytest.fixture(scope="module")
def table() -> pd.DataFrame:
    return pd.read_parquet(FEATURES)


@pytest.fixture(scope="module")
def history() -> F.History:
    return F.History.from_parquet(HISTORY)


@pytest.fixture(scope="module")
def app_module():
    os.environ.setdefault("MODEL_DIR", str(ROOT / "artifacts/bundle"))
    os.environ.setdefault("HISTORY_PATH", str(HISTORY))
    spec = importlib.util.spec_from_file_location("app", HERE / "app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["app"] = mod
    spec.loader.exec_module(mod)
    return mod


SEED = 20261115


@pytest.fixture(scope="module")
def client(app_module):
    from fastapi.testclient import TestClient
    with TestClient(app_module.app) as c:
        yield c


def payload(row: pd.Series, fields) -> dict:
    """A table row -> a v2 request body: exactly the contract's fields, JSON-native types."""
    out = {}
    for k in fields:
        v = row[k]
        if k == "claim_date":
            v = pd.Timestamp(v).date().isoformat()
        out[k] = v.item() if hasattr(v, "item") else v
    return out


def test_service_uses_the_shared_definition(app_module, client, table, monkeypatch):
    """The service imports the SAME function object as features.py -- no copy."""
    # 1. Same module object: app.py's `F` is the features module the pipeline uses.
    assert app_module.F is F, "app.py must import labs/lab11/features.py, not a copy of it"
    # 2. Nothing in app.py shadows the definition under its own name.
    own = getattr(app_module, "claims_in_last_90d", F.claims_in_last_90d)
    assert own is F.claims_in_last_90d, "app.py defines its own claims_in_last_90d"
    # 3. Behaviour: a request must go THROUGH features.claims_in_last_90d. A service
    #    that counts claims itself never calls the spy, and this fails.
    calls = []
    real = F.claims_in_last_90d

    def spy(*a, **kw):
        calls.append(a)
        return real(*a, **kw)

    monkeypatch.setattr(F, "claims_in_last_90d", spy)
    row = table[table["month_index"] == 12].iloc[0]
    r = client.post("/predict", json=payload(row, app_module.Claim.model_fields))
    assert r.status_code == 200, r.text
    assert len(calls) == 1, f"the service computed the feature without features.py ({len(calls)} calls)"
    assert calls[0][1:3] == (row["policy_id"], row["claim_id"])


def test_training_features_equal_online_features(table, history):
    """The training table's claims_in_last_90d equals the online function, row by row."""
    sample = table.sample(n=2000, random_state=SEED)
    online = [F.claims_in_last_90d(history, p, c, d)
              for p, c, d in zip(sample["policy_id"], sample["claim_id"], sample["claim_date"], strict=True)]
    mismatch = sample.assign(online=online).query("claims_in_last_90d != online")
    assert mismatch.empty, (
        f"{len(mismatch)} of {len(sample)} training rows differ from the online definition, e.g.\n"
        f"{mismatch[['claim_id', 'policy_id', 'claims_in_last_90d', 'online']].head().to_string()}")


def test_definition_never_sees_the_future(table):
    """Delete everything filed after a claim; its feature must not change."""
    t = table[["claim_id", "policy_id", "claim_date"]].assign(seq=table["claim_id"].map(F.filing_seq))
    full = F.History.from_frame(t)
    # Claims on multi-claim policies: the only ones where the future could leak in.
    multi = t[t.groupby("policy_id")["claim_id"].transform("size") > 1]
    sample = multi.sample(n=500, random_state=SEED)
    by_policy = {p: g for p, g in t[t["policy_id"].isin(sample["policy_id"])].groupby("policy_id")}

    changed, has_future = [], 0
    for _, c in sample.iterrows():
        on_policy = by_policy[c["policy_id"]]
        later = on_policy[on_policy["seq"] > c["seq"]]
        gap = (pd.to_datetime(later["claim_date"]) - pd.Timestamp(c["claim_date"])).dt.days.abs()
        has_future += bool((gap <= F.WINDOW_DAYS).any())
        past_only = F.History.from_frame(on_policy[on_policy["seq"] <= c["seq"]])
        before = F.claims_in_last_90d(full, c["policy_id"], c["claim_id"], c["claim_date"])
        after = F.claims_in_last_90d(past_only, c["policy_id"], c["claim_id"], c["claim_date"])
        if before != after:
            changed.append((c["claim_id"], before, after))

    # The test only has teeth if the sample contains claims with later claims nearby.
    assert has_future >= 50, f"only {has_future} sampled claims have a later claim within 90 days"
    assert not changed, (f"{len(changed)} of {len(sample)} values change when the future is deleted "
                         f"(claim, with future, without): {changed[:5]}")


def test_service_reproduces_the_pipeline(app_module, client, table):
    """For real holdout claims, /predict returns exactly the pipeline's p_reject."""
    pred = pd.read_parquet(PREDICTIONS).set_index("claim_id")["p_reject"]
    hold = table[table["month_index"].between(12, 13)].sample(n=300, random_state=SEED)
    fields = app_module.Claim.model_fields
    body = {"claims": [payload(r, fields) for _, r in hold.iterrows()]}
    r = client.post("/predict/batch", json=body)
    assert r.status_code == 200, r.text
    served = {d["claim_id"]: d["p_reject"] for d in r.json()}
    # Compare to 6 dp: the precision the service returns.
    diff = [(cid, round(float(pred[cid]), 6), served[cid]) for cid in hold["claim_id"]
            if round(float(pred[cid]), 6) != served[cid]]
    assert not diff, (f"service and pipeline disagree on {len(diff)} of {len(hold)} holdout claims "
                      f"(claim, pipeline, service): {diff[:5]}")
