"""Lab 10 -- Policy History service tests (written from SPEC.md before app.py).

    DATA_DIR=data/claims pytest -q labs/lab10/tests
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT = next(
    d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
    if (d / "pyproject.toml").exists()
)
DATA_DIR = ROOT / "data" / "claims"
APP_PATH = ROOT / "labs" / "lab10" / "app.py"

FORBIDDEN_FIELDS = {
    "rejected",
    "approved_amount",
    "assessor_note_length",
    "diagnosis_text",
}


def _load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    policies = pd.read_parquet(DATA_DIR / "policies.parquet")
    claims = pd.read_parquet(DATA_DIR / "claims.parquet")
    claims["claim_date_d"] = pd.to_datetime(claims["claim_date"]).dt.date
    policies["start_date_d"] = pd.to_datetime(policies["policy_start_date"]).dt.date
    return policies, claims


POLICIES_DF, CLAIMS_DF = _load_data()


def _sample_multi_claim_policy() -> tuple[str, pd.DataFrame]:
    counts = CLAIMS_DF.groupby("policy_id").size()
    multi = counts[counts >= 3].index.tolist()
    # Pick one that also has at least one 2024 claim so as_of = claim_date + 365d is <= 2025-12-31
    for pid in multi:
        sub = CLAIMS_DF[CLAIMS_DF["policy_id"] == pid].sort_values("claim_id")
        if (sub["claim_date_d"] <= date(2024, 12, 31)).any():
            return str(pid), sub
    raise RuntimeError("No multi-claim 2024 policy found in dataset")


def _sample_zero_claim_policy() -> str:
    claimed_pids = set(CLAIMS_DF["policy_id"].unique())
    for pid in POLICIES_DF["policy_id"]:
        if pid not in claimed_pids:
            return str(pid)
    raise RuntimeError("No zero-claim policy found in dataset")


MULTI_PID, MULTI_CLAIMS = _sample_multi_claim_policy()
ZERO_PID = _sample_zero_claim_policy()
UNKNOWN_PID = "AUR-9999999"


@pytest.fixture(scope="module")
def client():
    spec = importlib.util.spec_from_file_location("lab10_app", APP_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab10_app"] = mod
    spec.loader.exec_module(mod)
    with TestClient(mod.app) as c:
        yield c


def _assert_no_forbidden(resp_text: str) -> None:
    for field in FORBIDDEN_FIELDS:
        assert field not in resp_text, f"Forbidden field {field!r} leaked in response"


def test_health_and_ready(client: TestClient) -> None:
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_ready = client.get("/ready")
    assert r_ready.status_code == 200
    assert r_ready.json()["status"] == "ready"


def test_get_policy_details(client: TestClient) -> None:
    row = POLICIES_DF[POLICIES_DF["policy_id"] == MULTI_PID].iloc[0]
    r = client.get(f"/policies/{MULTI_PID}")
    assert r.status_code == 200, r.text
    _assert_no_forbidden(r.text)

    body = r.json()
    assert body == {
        "policy_id": MULTI_PID,
        "plan": str(row["plan"]),
        "sum_insured": int(row["sum_insured"]),
        "policy_start_date": row["start_date_d"].isoformat(),
        "eldest_age": int(row["eldest_age"]),
        "declared_ped": bool(row["declared_ped"]),
        "language": str(row["language"]),
        "city_tier": int(row["city_tier"]),
    }


def test_get_claims_default_and_as_of_ordering(client: TestClient) -> None:
    # Default as_of = 2025-12-31
    r_all = client.get(f"/policies/{MULTI_PID}/claims")
    assert r_all.status_code == 200, r_all.text
    _assert_no_forbidden(r_all.text)
    body = r_all.json()
    assert body["policy_id"] == MULTI_PID
    assert body["as_of"] == "2025-12-31"
    expected_ids = MULTI_CLAIMS["claim_id"].tolist()
    assert [c["claim_id"] for c in body["claims"]] == expected_ids

    # Check exact allowed keys only
    for item in body["claims"]:
        assert set(item.keys()) == {"claim_id", "claim_date", "claim_amount", "diagnosis_group"}

    # Filter as_of = earliest claim date
    cutoff = MULTI_CLAIMS["claim_date_d"].min()
    r_cut = client.get(f"/policies/{MULTI_PID}/claims", params={"as_of": cutoff.isoformat()})
    assert r_cut.status_code == 200
    _assert_no_forbidden(r_cut.text)
    expected_sub = MULTI_CLAIMS[MULTI_CLAIMS["claim_date_d"] <= cutoff]
    assert [c["claim_id"] for c in r_cut.json()["claims"]] == expected_sub["claim_id"].tolist()


def test_zero_claim_policy_claims_and_summary(client: TestClient) -> None:
    r_claims = client.get(f"/policies/{ZERO_PID}/claims")
    assert r_claims.status_code == 200
    assert r_claims.json()["claims"] == []

    r_sum = client.get(f"/policies/{ZERO_PID}/summary")
    assert r_sum.status_code == 200
    _assert_no_forbidden(r_sum.text)
    assert r_sum.json() == {
        "policy_id": ZERO_PID,
        "as_of": "2025-12-31",
        "claims_total": 0,
        "claims_in_last_365d": 0,
        "amount_claimed_last_365d": 0.0,
        "first_claim_date": None,
        "last_claim_date": None,
    }


def test_summary_exact_values_and_365_day_boundary(client: TestClient) -> None:
    # Pick a 2024 claim on MULTI_PID so claim_date + 365d falls within 2025-12-31
    d2024 = MULTI_CLAIMS[MULTI_CLAIMS["claim_date_d"] <= date(2024, 12, 31)]["claim_date_d"].iloc[0]

    for offset in (364, 365):
        ask = d2024 + timedelta(days=offset)
        r = client.get(f"/policies/{MULTI_PID}/summary", params={"as_of": ask.isoformat()})
        assert r.status_code == 200, r.text
        _assert_no_forbidden(r.text)
        body = r.json()

        upto = MULTI_CLAIMS[MULTI_CLAIMS["claim_date_d"] <= ask]
        window_start = ask - timedelta(days=365)
        recent = upto[upto["claim_date_d"] > window_start]

        assert body["claims_total"] == len(upto)
        assert body["claims_in_last_365d"] == len(recent)
        assert body["amount_claimed_last_365d"] == pytest.approx(float(recent["claim_amount"].sum()), rel=1e-6)
        assert body["first_claim_date"] == upto["claim_date_d"].min().isoformat()
        assert body["last_claim_date"] == upto["claim_date_d"].max().isoformat()


@pytest.mark.parametrize("bad_id", ["BAD-123", "AUR-12", "AUR-12345678", "7000000"])
def test_malformed_policy_id_is_422(client: TestClient, bad_id: str) -> None:
    assert client.get(f"/policies/{bad_id}").status_code == 422
    assert client.get(f"/policies/{bad_id}/claims").status_code == 422
    assert client.get(f"/policies/{bad_id}/summary").status_code == 422


def test_unknown_policy_is_404(client: TestClient) -> None:
    assert client.get(f"/policies/{UNKNOWN_PID}").status_code == 404
    assert client.get(f"/policies/{UNKNOWN_PID}/claims").status_code == 404
    assert client.get(f"/policies/{UNKNOWN_PID}/summary").status_code == 404


@pytest.mark.parametrize("bad_date", ["2023-12-31", "2026-01-01", "not-a-date"])
def test_invalid_or_out_of_range_date_is_422_even_for_unknown_policy(
    client: TestClient, bad_date: str
) -> None:
    # 422 validation must win over 404 lookup
    for pid in (MULTI_PID, UNKNOWN_PID):
        assert client.get(f"/policies/{pid}/claims", params={"as_of": bad_date}).status_code == 422
        assert client.get(f"/policies/{pid}/summary", params={"as_of": bad_date}).status_code == 422
