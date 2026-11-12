#!/usr/bin/env python3
"""Policy history from a single, startup-indexed warehouse extract."""

import os
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter
from typing import Annotated

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi import Path as PathParam

EARLIEST = date(2024, 1, 1)
LATEST = date(2025, 12, 31)
POLICY_COLUMNS = [
    "policy_id", "plan", "sum_insured", "policy_start_date", "eldest_age",
    "declared_ped", "language", "city_tier",
]
CLAIM_COLUMNS = [
    "claim_id", "policy_id", "claim_date", "claim_amount", "diagnosis_group",
]
PolicyID = Annotated[str, PathParam(pattern=r"^AUR-\d{7}$")]
AsOf = Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ready = False
    started = perf_counter()
    data_dir = Path(os.environ.get("DATA_DIR", "/data"))
    policies = pd.read_parquet(data_dir / "policies.parquet", columns=POLICY_COLUMNS)
    claims = pd.read_parquet(data_dir / "claims.parquet", columns=CLAIM_COLUMNS)
    policy_index = {}
    for row in policies.itertuples(index=False):
        policy_index[str(row.policy_id)] = {
            "policy_id": str(row.policy_id), "plan": str(row.plan),
            "sum_insured": int(row.sum_insured),
            "policy_start_date": pd.Timestamp(row.policy_start_date).date().isoformat(),
            "eldest_age": int(row.eldest_age), "declared_ped": bool(row.declared_ped),
            "language": str(row.language), "city_tier": int(row.city_tier),
        }
    claim_index = {}
    for row in claims.sort_values("claim_id").itertuples(index=False):
        claim_index.setdefault(str(row.policy_id), []).append({
            "claim_id": str(row.claim_id),
            "claim_date": pd.Timestamp(row.claim_date).date().isoformat(),
            "claim_amount": float(row.claim_amount),
            "diagnosis_group": str(row.diagnosis_group),
        })
    app.state.policies = policy_index
    app.state.claims = claim_index
    app.state.readiness = {
        "status": "ready", "policies": len(policies), "claims": len(claims),
        "load_ms": (perf_counter() - started) * 1000,
    }
    del policies, claims
    app.state.ready = True
    try:
        yield
    finally:
        app.state.ready = False


app = FastAPI(lifespan=lifespan)


def checked_date(value: str | None) -> date:
    if value is None:
        return LATEST
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, "as_of must be a valid YYYY-MM-DD date") from None
    if not EARLIEST <= parsed <= LATEST:
        raise HTTPException(422, "as_of must be between 2024-01-01 and 2025-12-31")
    return parsed


def lookup(policy_id: str):
    if not getattr(app.state, "ready", False):
        raise HTTPException(503, "Data is not loaded")
    policy = app.state.policies.get(policy_id)
    if policy is None:
        raise HTTPException(404, "Policy not found")
    return policy


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    if not getattr(app.state, "ready", False):
        raise HTTPException(503, "Data is not loaded")
    return app.state.readiness


@app.get("/policies/{policy_id}")
async def policy(policy_id: PolicyID):
    return lookup(policy_id)


@app.get("/policies/{policy_id}/claims")
async def policy_claims(policy_id: PolicyID, as_of: AsOf = None):
    cutoff = checked_date(as_of).isoformat()
    lookup(policy_id)
    return {
        "policy_id": policy_id, "as_of": cutoff,
        "claims": [c for c in app.state.claims.get(policy_id, [])
                   if c["claim_date"] <= cutoff],
    }


@app.get("/policies/{policy_id}/summary")
async def summary(policy_id: PolicyID, as_of: AsOf = None):
    cutoff = checked_date(as_of)
    lookup(policy_id)
    history = [c for c in app.state.claims.get(policy_id, [])
               if c["claim_date"] <= cutoff.isoformat()]
    boundary = (cutoff - timedelta(days=365)).isoformat()
    recent = [c for c in history if c["claim_date"] > boundary]
    dates = [c["claim_date"] for c in history]
    return {
        "policy_id": policy_id, "as_of": cutoff.isoformat(),
        "claims_total": len(history), "claims_in_last_365d": len(recent),
        "amount_claimed_last_365d": sum((c["claim_amount"] for c in recent), 0.0),
        "first_claim_date": min(dates, default=None),
        "last_claim_date": max(dates, default=None),
    }
