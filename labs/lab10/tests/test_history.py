"""Lab 10 -- our tests for the Policy History service. They ARE labs/lab10/SPEC.md.

    DATA_DIR=data/claims pytest -q labs/lab10/tests                       # in-process, labs/lab10/app.py
    BASE_URL=http://host.docker.internal:18002 pytest -q labs/lab10/tests  # against the running container

Every expected value is computed here from the parquet files, never typed in,
so a service cannot pass by hard-coding answers. Test names follow the spec's
test plan. Draft by Claude (AI) for the team to review and edit.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = next(d for d in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents)
            if (d / "pyproject.toml").exists())
APP = ROOT / "labs" / "lab10" / "app.py"

# SPEC "Constants"
HISTORY_START = dt.date(2024, 1, 1)
EXTRACT_DATE = dt.date(2025, 12, 31)

# SPEC "Never returned"
FORBIDDEN_FIELDS = ["rejected", "approved_amount", "assessor_note_length", "diagnosis_text"]

POLICY_FIELDS = {"policy_id", "plan", "sum_insured", "policy_start_date", "eldest_age",
                 "declared_ped", "language", "city_tier"}
CLAIM_FIELDS = {"claim_id", "claim_date", "claim_amount", "diagnosis_group"}
SUMMARY_FIELDS = {"policy_id", "as_of", "claims_total", "claims_in_last_365d", "amount_claimed_last_365d",
                  "first_claim_date", "last_claim_date"}

MALFORMED_IDS = ["aur-7000803", "AUR-123", "AUR-70008030", "AUR-700080A", "banana",
                 "AUR_7000803", "AUR-7000803 "]
MALFORMED_DATES = ["2025-13-01", "2025-02-30", "31-12-2025", "2025/12/31", "20251231",
                   "today", "2025-12-31T00:00:00", ""]
OUT_OF_RANGE_DATES = ["2023-12-31", "2026-01-01", "1999-01-01", "2030-06-15"]
UNKNOWN_ID = "AUR-9999999"


# ---- the data: where every expected value comes from ---------------------------

def _data_dir() -> Path:
    d = Path(os.environ.get("DATA_DIR", "data/claims"))
    return d if d.is_absolute() else ROOT / d


@pytest.fixture(scope="module")
def policies() -> pd.DataFrame:
    p = pd.read_parquet(_data_dir() / "policies.parquet")
    p["policy_start_date"] = pd.to_datetime(p["policy_start_date"]).dt.date
    return p.set_index("policy_id", drop=False)


@pytest.fixture(scope="module")
def claims() -> pd.DataFrame:
    """All columns, including the forbidden ones: the leak test needs their values."""
    c = pd.read_parquet(_data_dir() / "claims.parquet")
    c["claim_date"] = pd.to_datetime(c["claim_date"]).dt.date
    return c


def expected_claims(claims: pd.DataFrame, policy_id: str, as_of: dt.date) -> list[dict]:
    """SPEC /claims: claim_date <= as_of, ascending claim_id, exactly four fields."""
    rows = claims[(claims["policy_id"] == policy_id) & (claims["claim_date"] <= as_of)]
    rows = rows.sort_values("claim_id")
    return [{"claim_id": r.claim_id, "claim_date": r.claim_date.isoformat(),
             "claim_amount": float(r.claim_amount), "diagnosis_group": r.diagnosis_group}
            for r in rows.itertuples()]


def expected_summary(claims: pd.DataFrame, policy_id: str, as_of: dt.date) -> dict:
    """SPEC /summary. The window is  as_of - 365 days < claim_date <= as_of."""
    upto = claims[(claims["policy_id"] == policy_id) & (claims["claim_date"] <= as_of)]
    window = upto[upto["claim_date"] > as_of - dt.timedelta(days=365)]
    return {
        "policy_id": policy_id,
        "as_of": as_of.isoformat(),
        "claims_total": int(len(upto)),
        "claims_in_last_365d": int(len(window)),
        "amount_claimed_last_365d": float(window["claim_amount"].sum()),
        "first_claim_date": upto["claim_date"].min().isoformat() if len(upto) else None,
        "last_claim_date": upto["claim_date"].max().isoformat() if len(upto) else None,
    }


# ---- policies chosen from the data for their edge cases ------------------------

@pytest.fixture(scope="module")
def busiest(claims) -> str:
    """The policy with the most claims (9 in this extract)."""
    return claims["policy_id"].value_counts().idxmax()


@pytest.fixture(scope="module")
def same_day(claims) -> str:
    """A policy with two claims on the same date: filing order must come from claim_id."""
    dup = claims[claims.duplicated(["policy_id", "claim_date"], keep=False)]
    return sorted(dup["policy_id"].unique())[0]


@pytest.fixture(scope="module")
def no_claims(policies, claims) -> str:
    """A known policy with no claims at all."""
    return sorted(set(policies["policy_id"]) - set(claims["policy_id"]))[0]


@pytest.fixture(scope="module")
def boundary(claims) -> tuple[str, dt.date]:
    """A policy and claim date d whose d + 365 is still answerable (<= EXTRACT_DATE),
    and with no other claim within a day of d, so the boundary tests are unambiguous."""
    c = claims.sort_values("claim_id")
    for pid, g in c.groupby("policy_id"):
        dates = sorted(g["claim_date"])
        for d in dates:
            if d + dt.timedelta(days=365) > EXTRACT_DATE:
                continue
            others = [x for x in dates if x != d]
            if all(abs((x - d).days) > 400 for x in others):
                return pid, d
    pytest.fail("no policy in the data suits the window-boundary test")


@pytest.fixture(scope="module")
def sample_policies(claims) -> list[str]:
    """A fixed, reproducible sample of policies that have claims."""
    ids = sorted(claims["policy_id"].unique())
    return ids[::max(1, len(ids) // 25)][:25]


# ---- the client: in-process, or over HTTP when BASE_URL is set -----------------

@pytest.fixture(scope="module")
def client():
    base = os.environ.get("BASE_URL")
    if base:
        import httpx
        with httpx.Client(base_url=base, timeout=30) as c:
            yield c
        return
    if not APP.exists():
        pytest.fail(f"{APP.relative_to(ROOT)} does not exist yet")
    from fastapi.testclient import TestClient
    os.environ.setdefault("DATA_DIR", str(_data_dir()))
    spec = importlib.util.spec_from_file_location("app", APP)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["app"] = mod          # Pydantic resolves annotations via sys.modules
    spec.loader.exec_module(mod)
    with TestClient(mod.app) as c:    # `with` runs the lifespan: the data is loaded here
        yield c


# ---- health and readiness ------------------------------------------------------

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ready_counts_equal_the_data(client, policies, claims):
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready", "policies": len(policies), "claims": len(claims)}


# ---- GET /policies/{id} --------------------------------------------------------

def test_policy_fields_and_values(client, policies, sample_policies, no_claims):
    for pid in [*sample_policies[:10], no_claims]:
        r = client.get(f"/policies/{pid}")
        assert r.status_code == 200, pid
        body = r.json()
        assert set(body) == POLICY_FIELDS, pid
        row = policies.loc[pid]
        assert body == {
            "policy_id": pid,
            "plan": row.plan,
            "sum_insured": int(row.sum_insured),
            "policy_start_date": row.policy_start_date.isoformat(),
            "eldest_age": int(row.eldest_age),
            "declared_ped": bool(row.declared_ped),
            "language": row.language,
            "city_tier": int(row.city_tier),
        }, pid


def test_policy_types(client, busiest):
    body = client.get(f"/policies/{busiest}").json()
    for k in ("sum_insured", "eldest_age", "city_tier"):
        assert type(body[k]) is int, k            # not float, not bool
    assert type(body["declared_ped"]) is bool
    for k in ("policy_id", "plan", "policy_start_date", "language"):
        assert type(body[k]) is str, k


# ---- GET /policies/{id}/claims -------------------------------------------------

@pytest.mark.parametrize("as_of", ["2024-01-01", "2024-06-30", "2025-02-28", "2025-12-31"])
def test_claims_match_the_data(client, claims, sample_policies, as_of):
    d = dt.date.fromisoformat(as_of)
    for pid in sample_policies:
        r = client.get(f"/policies/{pid}/claims", params={"as_of": as_of})
        assert r.status_code == 200, pid
        body = r.json()
        assert body["policy_id"] == pid
        assert body["as_of"] == as_of
        assert body["claims"] == expected_claims(claims, pid, d), (pid, as_of)


def test_claims_exactly_four_fields(client, busiest):
    body = client.get(f"/policies/{busiest}/claims").json()
    assert body["claims"], "the busiest policy must have claims"
    for c in body["claims"]:
        assert set(c) == CLAIM_FIELDS


def test_claims_order_is_filing_order_even_on_the_same_day(client, claims, same_day):
    body = client.get(f"/policies/{same_day}/claims").json()
    ids = [c["claim_id"] for c in body["claims"]]
    assert ids == sorted(ids)
    assert ids == [c["claim_id"] for c in expected_claims(claims, same_day, EXTRACT_DATE)]


def test_claims_busiest_policy(client, claims, busiest):
    body = client.get(f"/policies/{busiest}/claims").json()
    assert body["claims"] == expected_claims(claims, busiest, EXTRACT_DATE)


def test_claims_default_as_of_is_extract_date(client, busiest):
    default = client.get(f"/policies/{busiest}/claims").json()
    explicit = client.get(f"/policies/{busiest}/claims", params={"as_of": "2025-12-31"}).json()
    assert default["as_of"] == "2025-12-31"
    assert default == explicit


def test_claims_policy_without_claims_is_200_empty(client, no_claims):
    r = client.get(f"/policies/{no_claims}/claims")
    assert r.status_code == 200
    assert r.json()["claims"] == []


# ---- GET /policies/{id}/summary ------------------------------------------------

@pytest.mark.parametrize("as_of", ["2024-01-01", "2024-12-31", "2025-02-28", "2025-12-31"])
def test_summary_matches_the_data(client, claims, sample_policies, as_of):
    d = dt.date.fromisoformat(as_of)
    for pid in sample_policies:
        r = client.get(f"/policies/{pid}/summary", params={"as_of": as_of})
        assert r.status_code == 200, pid
        body = r.json()
        assert set(body) == SUMMARY_FIELDS
        assert body == expected_summary(claims, pid, d), (pid, as_of)


def test_summary_busiest_policy(client, claims, busiest):
    assert client.get(f"/policies/{busiest}/summary").json() == \
        expected_summary(claims, busiest, EXTRACT_DATE)


def test_summary_default_as_of_is_extract_date(client, busiest):
    default = client.get(f"/policies/{busiest}/summary").json()
    explicit = client.get(f"/policies/{busiest}/summary", params={"as_of": "2025-12-31"}).json()
    assert default["as_of"] == "2025-12-31"
    assert default == explicit


def test_summary_policy_without_claims(client, no_claims):
    r = client.get(f"/policies/{no_claims}/summary")
    assert r.status_code == 200
    assert r.json() == {
        "policy_id": no_claims, "as_of": "2025-12-31", "claims_total": 0,
        "claims_in_last_365d": 0, "amount_claimed_last_365d": 0.0,
        "first_claim_date": None, "last_claim_date": None,
    }


# ---- the 365-day window: as_of - 365 days < claim_date <= as_of -----------------

def _in_window(client, pid: str, as_of: dt.date) -> int:
    r = client.get(f"/policies/{pid}/summary", params={"as_of": as_of.isoformat()})
    assert r.status_code == 200
    return r.json()["claims_in_last_365d"]


def test_window_claim_on_as_of_is_inside(client, boundary):
    pid, d = boundary
    assert _in_window(client, pid, d) == 1


def test_window_claim_364_days_earlier_is_inside(client, boundary):
    pid, d = boundary
    assert _in_window(client, pid, d + dt.timedelta(days=364)) == 1


def test_window_claim_exactly_365_days_earlier_is_outside(client, boundary):
    pid, d = boundary
    assert _in_window(client, pid, d + dt.timedelta(days=365)) == 0


# ---- dates the service must refuse, and the ones it must answer -----------------

@pytest.mark.parametrize("endpoint", ["claims", "summary"])
@pytest.mark.parametrize("as_of", OUT_OF_RANGE_DATES)
def test_out_of_range_date_is_422(client, busiest, endpoint, as_of):
    r = client.get(f"/policies/{busiest}/{endpoint}", params={"as_of": as_of})
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("endpoint", ["claims", "summary"])
@pytest.mark.parametrize("as_of", ["2024-01-01", "2025-12-31"])
def test_range_ends_are_answered(client, busiest, endpoint, as_of):
    assert client.get(f"/policies/{busiest}/{endpoint}", params={"as_of": as_of}).status_code == 200


# ---- malformed and unknown -----------------------------------------------------

@pytest.mark.parametrize("path", ["/policies/{}", "/policies/{}/claims", "/policies/{}/summary"])
@pytest.mark.parametrize("pid", MALFORMED_IDS)
def test_malformed_id_is_422(client, path, pid):
    r = client.get(path.format(pid))
    assert r.status_code == 422, (pid, r.status_code, r.text)


@pytest.mark.parametrize("endpoint", ["claims", "summary"])
@pytest.mark.parametrize("as_of", MALFORMED_DATES)
def test_malformed_date_is_422(client, busiest, endpoint, as_of):
    r = client.get(f"/policies/{busiest}/{endpoint}", params={"as_of": as_of})
    assert r.status_code == 422, (as_of, r.status_code, r.text)


@pytest.mark.parametrize("path", ["/policies/{}", "/policies/{}/claims", "/policies/{}/summary"])
def test_unknown_policy_is_404(client, path):
    r = client.get(path.format(UNKNOWN_ID))
    assert r.status_code == 404
    assert "detail" in r.json()


# ---- order of checks: 422 before 404 -------------------------------------------

@pytest.mark.parametrize("endpoint", ["claims", "summary"])
def test_malformed_id_and_bad_date_is_422(client, endpoint):
    assert client.get(f"/policies/banana/{endpoint}",
                      params={"as_of": "2025-13-01"}).status_code == 422


@pytest.mark.parametrize("endpoint", ["claims", "summary"])
@pytest.mark.parametrize("as_of", ["2025-13-01", "2026-01-01"])
def test_unknown_id_and_bad_date_is_422_not_404(client, endpoint, as_of):
    r = client.get(f"/policies/{UNKNOWN_ID}/{endpoint}", params={"as_of": as_of})
    assert r.status_code == 422, (as_of, r.status_code)


# ---- never returned, and never a 500 -------------------------------------------

def _every_kind_of_response(client, busiest, same_day, no_claims):
    """Successes and errors from every endpoint."""
    yield client.get("/health")
    yield client.get("/ready")
    for pid in (busiest, same_day, no_claims):
        yield client.get(f"/policies/{pid}")
        for ep in ("claims", "summary"):
            yield client.get(f"/policies/{pid}/{ep}")
            yield client.get(f"/policies/{pid}/{ep}", params={"as_of": "2024-06-30"})
    for ep in ("", "/claims", "/summary"):
        yield client.get(f"/policies/{UNKNOWN_ID}{ep}")
        yield client.get(f"/policies/banana{ep}")
    for ep in ("claims", "summary"):
        yield client.get(f"/policies/{busiest}/{ep}", params={"as_of": "2026-01-01"})
        yield client.get(f"/policies/{busiest}/{ep}", params={"as_of": "not-a-date"})


def test_forbidden_fields_never_returned(client, claims, busiest, same_day, no_claims):
    texts = set(claims["diagnosis_text"].dropna().unique())
    for r in _every_kind_of_response(client, busiest, same_day, no_claims):
        body = r.text
        for name in FORBIDDEN_FIELDS:
            assert name not in body, (r.url, name)
        leaked = [t for t in texts if t in body]
        assert not leaked, (r.url, leaked[:3])


def test_errors_leak_no_internals(client, busiest, same_day, no_claims):
    for r in _every_kind_of_response(client, busiest, same_day, no_claims):
        if r.status_code >= 400:
            for marker in ("Traceback", ".parquet", "/workspace", "/data/", 'File "'):
                assert marker not in r.text, (r.url, marker)


@pytest.mark.parametrize("path", [
    pytest.param("/policies/%00", id="null-byte-id"),
    pytest.param("/policies/AUR-7000803%0A", id="newline-after-id"),
    pytest.param("/policies/" + "A" * 5000, id="5000-char-id"),
    pytest.param("/policies/AUR-7000000/claims?as_of=" + "9" * 5000, id="5000-char-date"),
    pytest.param("/policies/AUR-7000000/summary?as_of=2025-12-31&as_of=2024-01-01",
                 id="as_of-twice"),
    pytest.param("/policies/AUR-7000000/summary?as_of=%00", id="null-byte-date"),
])
def test_odd_input_is_never_500(client, path):
    r = client.get(path)
    assert r.status_code < 500, (path, r.status_code, r.text[:200])
