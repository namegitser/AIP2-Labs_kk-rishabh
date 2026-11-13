"""Lab 10 -- the Aurora Policy History service. Implements labs/lab10/SPEC.md.

    DATA_DIR=data/claims uvicorn app:app --app-dir labs/lab10 --host 0.0.0.0 --port 18000

Endpoints
    GET /health                              liveness
    GET /ready                               readiness + row counts
    GET /policies/{policy_id}                the policy master row
    GET /policies/{policy_id}/claims         claims dated <= as_of, in filing order
    GET /policies/{policy_id}/summary        counts and amounts as of a date

Data is read once at startup from DATA_DIR (default /data). Only the columns the
spec names are read; the outcome and free-text columns are never loaded. If
loading fails the exception propagates, uvicorn logs it and exits non-zero.

Do NOT add `from __future__ import annotations` (Pydantic + the test loader).
"""
import datetime as dt
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import NamedTuple

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ---- SPEC "Constants": from the brief, not computed from the data ----------------
HISTORY_START = dt.date(2024, 1, 1)
EXTRACT_DATE = dt.date(2025, 12, 31)
WINDOW_DAYS = 365

POLICY_COLUMNS = ["policy_id", "plan", "sum_insured", "policy_start_date",
                  "eldest_age", "declared_ped", "language", "city_tier"]
CLAIM_COLUMNS = ["claim_id", "policy_id", "claim_date", "claim_amount", "diagnosis_group"]

POLICY_ID_RE = re.compile(r"AUR-[0-9]{7}")
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

STATE: dict = {}


class ClaimRow(NamedTuple):
    claim_id: str
    claim_date: dt.date
    claim_date_iso: str
    claim_amount: float
    diagnosis_group: str


# ---- loading ---------------------------------------------------------------------

def load_data(data_dir: Path) -> None:
    """Read only the spec's columns and build policy_id -> claims (sorted by claim_id).

    No try/except: a missing directory, file or column raises, and startup fails."""
    pol = pd.read_parquet(data_dir / "policies.parquet", columns=POLICY_COLUMNS)
    clm = pd.read_parquet(data_dir / "claims.parquet", columns=CLAIM_COLUMNS)

    policies = {
        r.policy_id: {
            "policy_id": str(r.policy_id),
            "plan": str(r.plan),
            "sum_insured": int(r.sum_insured),
            "policy_start_date": pd.Timestamp(r.policy_start_date).date().isoformat(),
            "eldest_age": int(r.eldest_age),
            "declared_ped": bool(r.declared_ped),
            "language": str(r.language),
            "city_tier": int(r.city_tier),
        }
        for r in pol.itertuples(index=False)
    }

    # filing order = ascending claim_id (DATA_CARD), not claim_date
    clm = clm.sort_values(["policy_id", "claim_id"], kind="stable")
    index: dict[str, list[ClaimRow]] = {}
    for r in clm.itertuples(index=False):
        d = pd.Timestamp(r.claim_date).date()
        index.setdefault(r.policy_id, []).append(
            ClaimRow(str(r.claim_id), d, d.isoformat(), float(r.claim_amount),
                     str(r.diagnosis_group)))

    STATE["policies"] = policies
    STATE["claims"] = {k: tuple(v) for k, v in index.items()}
    STATE["n_policies"] = len(pol)
    STATE["n_claims"] = len(clm)
    STATE["ready"] = True


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_data(Path(os.environ.get("DATA_DIR", "/data")))
    yield
    STATE.clear()


app = FastAPI(title="Aurora policy history", version="1.0", lifespan=lifespan)


# ---- response models: only the fields the spec names ------------------------------

class Policy(BaseModel):
    policy_id: str
    plan: str
    sum_insured: int
    policy_start_date: str
    eldest_age: int
    declared_ped: bool
    language: str
    city_tier: int


class Claim(BaseModel):
    claim_id: str
    claim_date: str
    claim_amount: float
    diagnosis_group: str


class ClaimsResponse(BaseModel):
    policy_id: str
    as_of: str
    claims: list[Claim]


class Summary(BaseModel):
    policy_id: str
    as_of: str
    claims_total: int
    claims_in_last_365d: int
    amount_claimed_last_365d: float
    first_claim_date: str | None
    last_claim_date: str | None


# ---- request checks, in the spec's order: id format, date format, date range, exists

def check_policy_id(policy_id: str) -> None:
    if not POLICY_ID_RE.fullmatch(policy_id):
        raise HTTPException(422, "malformed policy_id: expected AUR- followed by 7 digits")


def parse_as_of(as_of: str | None) -> dt.date:
    if as_of is None:
        return EXTRACT_DATE
    if not DATE_RE.fullmatch(as_of):
        raise HTTPException(422, "malformed as_of: expected a date as YYYY-MM-DD")
    try:
        d = dt.date.fromisoformat(as_of)
    except ValueError:
        raise HTTPException(422, "malformed as_of: not a real calendar date") from None
    if not HISTORY_START <= d <= EXTRACT_DATE:
        raise HTTPException(422, f"as_of out of range: answerable dates are "
                                 f"{HISTORY_START.isoformat()} to {EXTRACT_DATE.isoformat()}")
    return d


def require_policy(policy_id: str) -> dict:
    p = STATE["policies"].get(policy_id)
    if p is None:
        raise HTTPException(404, "policy not found")
    return p


def claims_up_to(policy_id: str, as_of: dt.date) -> list[ClaimRow]:
    return [c for c in STATE["claims"].get(policy_id, ()) if c.claim_date <= as_of]


# ---- endpoints -------------------------------------------------------------------

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    if not STATE.get("ready"):
        raise HTTPException(503, "not ready")
    return {"status": "ready", "policies": STATE["n_policies"], "claims": STATE["n_claims"]}


@app.get("/policies/{policy_id}", response_model=Policy)
def get_policy(policy_id: str) -> Policy:
    check_policy_id(policy_id)
    return Policy(**require_policy(policy_id))


@app.get("/policies/{policy_id}/claims", response_model=ClaimsResponse)
def get_claims(policy_id: str, as_of: str | None = None) -> ClaimsResponse:
    check_policy_id(policy_id)
    d = parse_as_of(as_of)
    require_policy(policy_id)
    return ClaimsResponse(
        policy_id=policy_id, as_of=d.isoformat(),
        claims=[Claim(claim_id=c.claim_id, claim_date=c.claim_date_iso,
                      claim_amount=c.claim_amount, diagnosis_group=c.diagnosis_group)
                for c in claims_up_to(policy_id, d)])


@app.get("/policies/{policy_id}/summary", response_model=Summary)
def get_summary(policy_id: str, as_of: str | None = None) -> Summary:
    check_policy_id(policy_id)
    d = parse_as_of(as_of)
    require_policy(policy_id)
    upto = claims_up_to(policy_id, d)
    start = d - dt.timedelta(days=WINDOW_DAYS)          # as_of - 365 < claim_date <= as_of
    window = [c for c in upto if c.claim_date > start]
    return Summary(
        policy_id=policy_id, as_of=d.isoformat(),
        claims_total=len(upto),
        claims_in_last_365d=len(window),
        amount_claimed_last_365d=float(sum(c.claim_amount for c in window)),
        first_claim_date=min(c.claim_date for c in upto).isoformat() if upto else None,
        last_claim_date=max(c.claim_date for c in upto).isoformat() if upto else None,
    )
