"""Lab 9 -- the claims-triage service.

    MODEL_DIR=artifacts/bundle uvicorn app:app --app-dir labs/lab09 --host 0.0.0.0 --port 18000 --reload
    # then, on your laptop: http://localhost:18000/docs

Endpoints
    POST /predict         one claim  -> decision
    POST /predict/batch   up to 500  -> decisions
    GET  /health          liveness: the process is up
    GET  /ready           readiness: the model is loaded and answering
    GET  /metadata        which model, which threshold, which fingerprint

The promise this service makes to its callers, and what test_contract.py checks:
  * a valid claim gets a decision, the threshold it was judged against, and the
    version of the model that judged it
  * malformed input gets a 422 that says what is wrong -- never a 500
  * anything the model must not see is refused at the door, not silently dropped

Layout: everything above the `YOURS` banner is provided and correct. See
CODE_GUIDE.md. Do NOT add `from __future__ import annotations` to this file --
see CONCEPTS.md, "Pydantic and postponed annotations".
"""
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException  # noqa: F401  (HTTPException: for your /ready)
from pydantic import BaseModel, ConfigDict, Field  # noqa: F401  (ConfigDict, Field: for your Claim)

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "/app/model"))
STATE: dict = {}


def load_bundle() -> None:
    """Read the bundle written by bundle.py: model + metadata (features, threshold, version)."""
    meta = json.loads((MODEL_DIR / "metadata.json").read_text())
    STATE["model"] = joblib.load(MODEL_DIR / "model.joblib")
    STATE["meta"] = meta
    STATE["features"] = meta["features"]
    STATE["categorical"] = meta["categorical"]
    STATE["boolean"] = meta["boolean"]
    STATE["threshold"] = float(meta["threshold"])
    STATE["version"] = meta["model_version"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Load the model once, at startup -- not on the first request."""
    t0 = time.perf_counter()
    load_bundle()
    STATE["load_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    yield
    STATE.clear()


app = FastAPI(title="Aurora claims triage", version="1.0", lifespan=lifespan)


class Decision(BaseModel):
    """What the service returns, per claim."""
    claim_id: str
    p_reject: float
    decision: Literal["auto_approve", "review"]
    threshold: float
    model_version: str


def to_frame(claims: list) -> pd.DataFrame:
    """Validated claims -> the model's feature frame, in the bundle's column order."""
    X = pd.DataFrame([c.model_dump() for c in claims])[STATE["features"]]
    for c in STATE["categorical"]:
        X[c] = X[c].astype("category")
    for c in STATE["boolean"]:
        X[c] = X[c].astype(int)
    return X


def decide(claims: list) -> list[Decision]:
    """Score validated claims and apply the Lab 8 operating threshold from the bundle."""
    p = STATE["model"].predict_proba(to_frame(claims))[:, 1]
    t = STATE["threshold"]
    return [Decision(claim_id=c.claim_id, p_reject=round(float(pi), 6),
                     decision="auto_approve" if pi < t else "review",
                     threshold=t, model_version=STATE["version"])
            for c, pi in zip(claims, p, strict=True)]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/metadata")
def metadata() -> dict:
    return {k: STATE["meta"][k] for k in
            ("model_version", "threshold", "prediction_fingerprint", "holdout_auc", "trained_with")}


# ════════════════════════════════════════════════════════════════════════════
#  YOURS -- the contract, and the three endpoints that use it.
# ════════════════════════════════════════════════════════════════════════════

Plan = Literal["bronze", "gold", "platinum", "silver"]
Language = Literal["en", "hi-en"]
Channel = Literal["agent", "app", "branch", "email"]
DiagnosisGroup = Literal[
    "accident_injury", "cardiac", "cataract", "cosmetic", "dengue",
    "dental_nonaccident", "gastro", "hernia", "infection_fever", "ivf",
    "kidney_stone", "knee_replacement", "maternity", "mental_health",
    "oncology", "orthopedic_fracture", "other", "respiratory"
]
AdmissionType = Literal["emergency", "planned"]
HospitalNetwork = Literal["excluded_provider", "network", "non_network"]
ClaimRoute = Literal["cashless", "reimbursement"]


class Claim(BaseModel):
    """One claim, as a caller sends it. This class IS the contract.

    It must accept exactly the fields in test_contract.py's FIELDS -- claim_id
    plus every feature your Lab 8 model uses -- and reject everything else.
    For each field choose the tightest honest type: a Literal of the allowed
    values for categories (look them up in the data, do not guess), bool for
    flags, and numeric bounds (Field(ge=..., le=...)) that no real claim
    violates but a typo would. See CODE_GUIDE.md §2.
    """
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    plan: Plan
    sum_insured: float = Field(gt=0)
    eldest_age: int = Field(ge=0, le=120)
    declared_ped: bool
    policy_tenure_months: float = Field(ge=0)
    language: Language
    city_tier: int = Field(ge=1, le=3)
    channel: Channel
    diagnosis_group: DiagnosisGroup
    admission_type: AdmissionType
    hospital_network: HospitalNetwork
    claim_route: ClaimRoute
    claim_amount: float = Field(gt=0)
    claim_to_si_ratio: float = Field(ge=0.0, le=1.0)
    length_of_stay_days: int = Field(ge=0)
    room_rent_ratio: float = Field(ge=0.0)
    documents_complete: bool
    notified_on_time: bool
    claims_in_last_90d: int = Field(ge=0)


class Batch(BaseModel):
    """{"claims": [Claim, ...]} -- at least 1, at most 500."""
    claims: list[Claim] = Field(min_length=1, max_length=500)


@app.post("/predict", response_model=Decision)
def predict(claim: Claim) -> Decision:
    return decide([claim])[0]


@app.post("/predict/batch", response_model=list[Decision])
def predict_batch(batch: Batch) -> list[Decision]:
    return decide(batch.claims)


@app.get("/ready")
def ready() -> dict:
    """200 {"status": "ready", "model_version": ..., "load_ms": ...} once the model
    is loaded; 503 before that. Liveness (/health) and readiness are different
    questions -- CONCEPTS.md says why an orchestrator needs both."""
    if "model" not in STATE:
        raise HTTPException(status_code=503, detail="model not loaded")
    return {
        "status": "ready",
        "model_version": STATE["version"],
        "load_ms": STATE["load_ms"],
    }
