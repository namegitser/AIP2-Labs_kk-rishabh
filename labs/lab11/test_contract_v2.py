"""Lab 11 -- the contract test, v2.  PROVIDED -- do not edit it to make it pass.

    MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \
        pytest labs/lab11/test_contract_v2.py -q                           # in-process, labs/lab11/app.py
    BASE_URL=http://host.docker.internal:18001 pytest labs/lab11/test_contract_v2.py -q

What changed from Lab 9: the client sends policy_id and claim_date, and must NOT
send claims_in_last_90d -- the service computes it. Everything else is Lab 9's
promise, unchanged.

Two rules, and they are the whole of the service's promise to its callers:
  1. A valid claim gets a decision, the threshold, and the model version.
  2. An invalid claim gets a 422 that says what is wrong. NEVER a 500.

A 500 tells the caller "our fault, retry". A 422 tells them "your fault, fix
it". Get that backwards and every malformed request becomes a retry storm.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import pytest

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
FIELDS = ["claim_id", "policy_id", "claim_date", "plan", "sum_insured", "eldest_age", "declared_ped",
          "policy_tenure_months", "language", "city_tier", "channel", "diagnosis_group",
          "admission_type", "hospital_network", "claim_route", "claim_amount",
          "claim_to_si_ratio", "length_of_stay_days", "room_rent_ratio",
          "documents_complete", "notified_on_time"]


def real_claim(i: int = 0) -> dict:
    df = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    row = df[df["month_index"] == 12].iloc[i][FIELDS].to_dict()
    row["claim_date"] = row["claim_date"].date().isoformat()
    return {k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()}


@pytest.fixture(scope="module")
def client():
    base = os.environ.get("BASE_URL")
    if base:
        import httpx
        with httpx.Client(base_url=base, timeout=30) as c:
            yield c
    else:
        from fastapi.testclient import TestClient
        import importlib.util
        spec = importlib.util.spec_from_file_location("app", Path(__file__).with_name("app.py"))
        mod = importlib.util.module_from_spec(spec)
        import sys
        sys.modules["app"] = mod          # Pydantic resolves annotations via sys.modules
        spec.loader.exec_module(mod)
        with TestClient(mod.app) as c:
            yield c


# ---- rule 1 ------------------------------------------------------------------
def test_valid_claim_gets_a_decision(client):
    r = client.post("/predict", json=real_claim())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["decision"] in {"auto_approve", "review"}
    assert 0.0 <= body["p_reject"] <= 1.0
    assert body["threshold"] < 0.5, "the Lab 8 operating point, not a default 0.5"
    assert body["model_version"].startswith("claims-triage-")


def test_batch_matches_single(client):
    claims = [real_claim(i) for i in range(20)]
    batch = client.post("/predict/batch", json={"claims": claims}).json()
    singles = [client.post("/predict", json=c).json() for c in claims]
    assert [b["p_reject"] for b in batch] == [s["p_reject"] for s in singles]


def test_readiness(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["status"] == "ready"


# ---- rule 2 ------------------------------------------------------------------
def _without(field):
    c = real_claim()
    c.pop(field)
    return c


def _with(**kw):
    c = real_claim()
    c.update(kw)
    return c


MALFORMED = {
    "missing field":            lambda: _without("plan"),
    "unknown plan":             lambda: _with(plan="diamond"),
    "unknown diagnosis":        lambda: _with(diagnosis_group="flu"),
    "negative amount":          lambda: _with(claim_amount=-100),
    "string for a number":      lambda: _with(sum_insured="five lakh"),
    "ratio out of range":       lambda: _with(claim_to_si_ratio=3.0),
    "leak column sent":         lambda: _with(assessor_note_length=412),
    "client-side window sent":  lambda: _with(claims_in_last_90d=2),
    "malformed policy_id":      lambda: _with(policy_id="7000803"),
    "impossible date":          lambda: _with(claim_date="2025-02-30"),
    "null for required field":  lambda: _with(language=None),
    "empty object":             lambda: {},
    "wrong top-level type":     lambda: [real_claim()],
    "batch too large":          None,   # handled separately below
}


@pytest.mark.parametrize("case", [k for k, v in MALFORMED.items() if v])
def test_malformed_is_422_never_500(client, case):
    r = client.post("/predict", json=MALFORMED[case]())
    assert r.status_code == 422, f"{case}: got {r.status_code} -- {r.text[:200]}"
    assert r.json().get("detail"), "a 422 must say what is wrong"


def test_not_json_is_422(client):
    r = client.post("/predict", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_batch_limit(client):
    r = client.post("/predict/batch", json={"claims": [real_claim()] * 501})
    assert r.status_code == 422
