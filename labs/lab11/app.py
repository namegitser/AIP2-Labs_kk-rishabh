"""Lab 11 -- the claims-triage service, v2.

    MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \
        uvicorn app:app --app-dir labs/lab11 --host 0.0.0.0 --port 18001

What changed from Lab 9 (CODE_GUIDE.md §5):
  * the client sends policy_id and claim_date, and must NOT send
    claims_in_last_90d -- the service computes it
  * the feature is computed by features.claims_in_last_90d: the SAME function
    the training pipeline (build_features.py) uses. Imported, never copied.
  * the claims history is loaded at startup from HISTORY_PATH -- data on a
    volume at run time, never baked into the image
  * /ready reports the model AND the history

Endpoints
    POST /predict         one claim  -> decision
    POST /predict/batch   up to 500  -> decisions
    GET  /health          liveness: the process is up
    GET  /ready           readiness: model and history loaded
    GET  /metadata        which model, which threshold, which fingerprint

Do NOT add `from __future__ import annotations` to this file: Pydantic resolves
the Claim annotations at class-creation time (Lab 9 CONCEPTS).
"""
import datetime as dt
import json
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

# features.py sits beside this file: in the repo (labs/lab11/) and in the image (/app).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # THE one definition of claims_in_last_90d
import telemetry  # Lab 13: telemetry and prediction logging

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "/app/model"))
HISTORY_PATH = Path(os.environ.get("HISTORY_PATH", "/data/history.parquet"))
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


def load_history() -> None:
    """Index every filed claim by policy once, so each request is an array lookup."""
    STATE["history"] = F.History.from_parquet(HISTORY_PATH)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Load the model and the history once, at startup -- not on the first request."""
    t0 = time.perf_counter()
    load_bundle()
    load_history()
    STATE["load_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    yield
    STATE.clear()


app = FastAPI(title="Aurora claims triage", version="2.0", lifespan=lifespan)
telemetry.setup(app)
TRACER, METER = telemetry.tracer(), telemetry.meter()
DECISIONS = METER.create_counter(
    "claims_decisions",
    unit="{claim}",
    description="Claims evaluated, by decision, language, channel, and model version",
)
P_REJECT = METER.create_histogram(
    "claims_p_reject",
    unit="1",
    description="Predicted p_reject score distribution",
    explicit_bucket_boundaries_advisory=[
        0.001, 0.005, 0.01, 0.015, 0.017, 0.02, 0.03, 0.05, 0.1, 0.2, 0.5, 1.0
    ],
)
LOG = telemetry.PredictionLog()


class Decision(BaseModel):
    """What the service returns, per claim."""
    claim_id: str
    p_reject: float
    decision: Literal["auto_approve", "review"]
    threshold: float
    model_version: str


def to_frame(claims: list) -> tuple[pd.DataFrame, list[dict]]:
    """Validated claims -> the model's feature frame, in the bundle's column order.

    claims_in_last_90d is computed here, by the shared definition, from the
    history -- never taken from the caller."""
    rows = [c.model_dump() for c in claims]
    history = STATE["history"]
    for r in rows:
        r["claims_in_last_90d"] = F.claims_in_last_90d(
            history, r["policy_id"], r["claim_id"], r["claim_date"])
    X = pd.DataFrame(rows)[STATE["features"]]
    for c in STATE["categorical"]:
        X[c] = X[c].astype("category")
    for c in STATE["boolean"]:
        X[c] = X[c].astype(int)
    return X, rows


def decide(claims: list) -> list[Decision]:
    """Score validated claims and apply the operating threshold from the bundle."""
    with TRACER.start_as_current_span("features"):
        X, rows = to_frame(claims)
    with TRACER.start_as_current_span("model.predict"):
        p = STATE["model"].predict_proba(X)[:, 1]
    t = STATE["threshold"]
    v = STATE["version"]

    decisions: list[Decision] = []
    log_rows: list[dict] = []
    for c, pi, row in zip(claims, p, rows, strict=True):
        p_val = round(float(pi), 6)
        dec_str = "auto_approve" if pi < t else "review"
        dec = Decision(
            claim_id=c.claim_id,
            p_reject=p_val,
            decision=dec_str,
            threshold=t,
            model_version=v,
        )
        decisions.append(dec)

        attrs = {
            "decision": dec_str,
            "language": c.language,
            "channel": c.channel,
            "model_version": v,
        }
        DECISIONS.add(1, attrs)
        P_REJECT.record(p_val, attrs)

        log_entry = dict(row)
        log_entry.update({
            "claim_id": c.claim_id,
            "claim_date": str(c.claim_date),
            "p_reject": p_val,
            "decision": dec_str,
            "threshold": t,
            "model_version": v,
        })
        log_rows.append(log_entry)

    LOG.write(log_rows)
    return decisions


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/metadata")
def metadata() -> dict:
    return {k: STATE["meta"][k] for k in
            ("model_version", "threshold", "prediction_fingerprint", "holdout_auc", "trained_with")}


# ── The v2 contract ─────────────────────────────────────────────────────────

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
    """One claim, as a caller sends it. This class IS the contract (v2).

    extra="forbid" refuses anything not listed -- including the leak column
    assessor_note_length and the client-side claims_in_last_90d, which the
    service now computes itself.
    """
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(pattern=r"^CLM-\d{7}$")     # filing order comes from the id
    policy_id: str = Field(pattern=r"^AUR-\d{7}$")
    claim_date: dt.date                               # a real date: 2025-02-30 is a 422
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
    """200 once the model AND the history are loaded; 503 before that."""
    if "model" not in STATE or "history" not in STATE:
        raise HTTPException(status_code=503, detail="model or history not loaded")
    return {
        "status": "ready",
        "model_version": STATE["version"],
        "history_policies": len(STATE["history"].by_policy),
        "load_ms": STATE["load_ms"],
    }
